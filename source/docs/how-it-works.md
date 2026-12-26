# How it works

> **From an earlier mod.** This page came with the kit from the mod it was first made for, and keeps its examples in
> plain words: where it speaks of the first, second or third boss, the Moon's fight, the companion, the charm, the
> truck, the flyer, the gathering, the march or the fire power, those were that mod's and aren't in this kit; the
> kit's pieces and the rules it shows are. ([CLAUDE.md](../CLAUDE.md) is the kit's own summary of the rules.)

This page is for anyone changing or extending the mod: how each part works, what the checks enforce, and the rules
any code must keep in each subsystem. For building and playing, see the [README](../README.md). To add something,
start from its checklist in [adding-things.md](adding-things.md); the boss kit and how to build a boss on it are
[boss-kit.md](boss-kit.md).

Its parts, in order:

- **The mask transformations**: [Pieces](#pieces), [Frame by frame](#frame-by-frame) and
  [Adding or changing a transformation](#adding-or-changing-a-transformation).
- **The checks**: [Checking changes without a ROM](#checking-changes-without-a-rom) (check.sh and the rules it
  enforces), [The play test](#the-play-test) and [Memory](#memory) (where code lives, and the budgets).
- **The tools**: [The scaffolding](#the-scaffolding-toolskitpy), [The generators](#the-generators),
  [The readers of other games' ROMs](#the-readers-of-other-games-roms) and
  [The ROM layout and the text table](#the-rom-layout-and-the-text-table).
- **The mod-wide kit**: [The lifecycle dispatcher](#the-lifecycle-dispatcher), [Whether Link can
  act](#whether-link-can-act), [Holds on Link](#holds-on-link), [Link's movement requests](#links-movement-requests),
  [What Link lands on and bumps](#what-link-lands-on-and-bumps), [Link's dash](#links-dash),
  [The input arbiter](#the-input-arbiter), [The music arbiter](#the-music-arbiter), [Sound effects and the mod's
  soundfont](#sound-effects-and-the-mods-soundfont) and [The actor traits table](#the-actor-traits-table).
- **The boss kit's machinery**: from [The boss kit and Link](#the-boss-kit-and-link) and [The boss
  fight](#the-boss-fight) to [The boss kit's rooms, seals and rewards](#the-boss-kits-rooms-seals-and-rewards), then
  [Engine pitfalls](#engine-pitfalls), the game's behaviour every boss and item meets.
- **The kit's general pieces and the world**: [Places](#places-the-scene-additions-table), puzzles and events,
  enemies, people, their hours and shops, solid pieces, scenes of the mod's own, imported models, skeletons, ocarina
  songs, timers and minigames, and [the save](#the-save-the-flag-registry-and-the-mods-save-area).
- **Items, bodies and blades**: [The item registry](#the-item-registry), [The pouch](#the-pouch), [Things on Link's
  limbs](#things-on-links-limbs), [Bodies on Link](#bodies-on-link-the-body-kit), [The blade
  registry](#the-blade-registry-and-the-blade-slot) and the small kits its effects use, and [The developer
  kit](#the-developer-kit).

## Pieces

| Piece | Where | Role |
| --- | --- | --- |
| `EnMaskDisguise` actor | `src/overlays/actors/ovl_En_Mask_Disguise/` | All of the transformation logic: the character table, object streaming, animation, drawing and abilities |
| The disguise's module | `src/code/z_mod_disguise.c` (`src/mod_disguise.h`) | Its dispatcher row spawns the actor while a mask with a character is worn (or a disguise is carried in) |
| Player hooks | `patches/0001-mod-hooks.patch` (`z_player.c`) | Hides Link while the character's drawn in his place; the rest is the kit's, which Player asks |
| Shared state | `gModDisguise` (`src/code/z_mod_disguise.c`, the module's own: never a field of `Player`'s) | Its actor and whether Link is hidden (overlays can't call each other's functions), forgotten at every scene start; Player asks it as `ModLink_CanAct(play, MOD_LINK_NOT_DISGUISED)` |
| Its buttons | The input arbiter (`MODINPUT_OWNER_DISGUISE`, [The input arbiter](#the-input-arbiter)) | B with its ability's label, the C buttons taken, D-Up and the revolver's D-Down, the Postman's A by an idle claim |
| Moving Link | Link's movement requests (`src/mod_link.h`, [Link's movement requests](#links-movement-requests)) | Its jumps, its run's speed scale, the Postman's forced run and speed floor |
| Persistence | `gModDisguiseCarried` (`src/code/z_mod_disguise.c`, the module's own) | Keeps the transformation across scene changes. RAM's only, never saved; the module's row forgets it as a file is loaded, after the moon crash and at a cycle's reset (`ModDisguise_Forget`, `onFileLoad`, `onMoonCrashAfter` and `onCycleReset`), so no disguise is carried into another file or cycle |
| Actor table / ROM layout | `actor_table.h`, `spec/mod_*.inc` | Registers `ACTOR_EN_MASK_DISGUISE` in an unused slot (0x013) and appends the overlay at the very end of the ROM, so no vanilla file moves (see [The ROM layout and the text table](#the-rom-layout-and-the-text-table)) |

## Frame by frame

1. The disguise's dispatcher row (`ModDisguise_FrameInput`, before Player reads his input) spawns one `EnMaskDisguise`
   once Link wears a mask with a character (`MOD_DISGUISE_HAS_CHARACTER`: every mask before the Giant's), or a
   disguise is carried in from the scene before, while there's none (`gModDisguise.actor`). It lives in
   `ACTORCAT_MISC` with `room = -1`, so room transitions don't unload it, and lets itself go once Link has been
   himself with no such mask on for `MASK_DISGUISE_LET_GO_FRAMES` (its sounds played out; a mask swapped for another
   keeps it): its 34 KB or so are off the actors' heap whenever no disguise can be wanted. Nothing it holds outlives
   turning back (Revert and Activate start its cooldowns, revolver and hint afresh), so nothing is lost with it.
2. When D-Pad Up is pressed while Link is in human form and standing or running, the actor streams the character's
   object (for example `object_cow`) into a ZeldaArena buffer of its own (`ModObjStream`, `src/mod_objstream.h`). This
   doesn't touch the scene's object slots, so it works in every scene. It starts with the kit's room check
   (`ModObjStream_StartIfRoom`: the actors' heap must keep `MODOBJSTREAM_MARGIN`, the play test's floor, in one free
   block beside the object): where it can't, D-Up is refused with the error sound, the mask stays on and nothing has
   begun, and a disguise carried into a scene without that room is dropped as it's restored (the mask stays on). An
   object that a block holds but that would leave less than the margin is refused too: the next thing the moment brings
   in (an attack's effect) would find no block. The play test refuses both kinds at the second boss's fight at night
   beside the third boss's colossus, its heap's largest block made smaller by the work buffer's move ("Memory": the
   moment holds every character's object since; `mm.Game.arena_pad`, `DISGUISE_REFUSED_PAD`): the Circus Leader's
   object, which no block holds then (`MODOBJSTREAM_NO_FIT`), and the largest character's a block holds, chosen from the
   heap then (the Gibdo's, refused for the margin: `MODOBJSTREAM_NO_MARGIN`).
3. Once the DMA completes, the actor builds a `SkelAnime` from the vanilla skeleton and sets
   `gModDisguise.isActive`. From then on, `Player_Draw` (asking `ModLink_CanAct`'s `MOD_LINK_NOT_DISGUISED`) skips
   Link's skeleton and puts his body part positions
   (used for targeting, held items and the Blast Mask) on his position, as it does when Goron Link is curled up.
4. Every frame, after Player has updated, the actor:
   - copies Link's position, rotation and floor (for the shadow);
   - picks the idle, move, air or ability animation from Link's state, with play speed scaled to Link's speed;
   - runs the B ability (Player no longer sees B or the C buttons: its claims) and any held effect (glide, levitate,
     guard);
   - asks the kit for Link's run's speed scale (`ModLink_SpeedScale`) and claims its buttons with B's label for
     Player's next update.
5. Turning back frees the buffer (at the start of the next update, since the frame that drew it may still be read by
   the RCP: `ModObjStream_Release`) and clears the shared state.

Abilities that move Link use Player's own systems. A jump is a *request* (`ModLink_RequestJump`, Link's movement
requests) that Player performs on its next update with its normal jump action. Gliding and levitating are requests
too: the Bunny Hood's glide a fall limit (`ModLink_FallLimit`), the Great Fairy's levitate a speed up held
(`ModLink_AirVelocity`) and then a fall limit, both with no fall damage (`ModLink_FallScale(play, 0)`), acted on as
Player's update begins while he's in his jump. The Keaton's blink is the dash kit's (`ModLinkDash_Try`, "Link's dash"):
a blink with no hold, kept as high as he is, refused (no poof) over a void, an exit, deep water, with no room for
his body or past a fight's playable area.

## Adding or changing a transformation

**The rules.** A character is a row of `sDisguiseInfo` plus its animation set; its animations come only from the
character's own object, each one its vanilla actor plays; its skeleton fits `MASK_DISGUISE_LIMB_BUF_COUNT` joints
(`tools/check_game_objects.py`); and the disguise's state is its module's own (`gModDisguise`), never a field of
Player's (`tools/check_hooks.py`).

Everything is in the `sDisguiseInfo` table in `z_en_mask_disguise.c`, which has one row per `PlayerMask`, and in
each character's animation set just above it:

```c
// PLAYER_MASK_ROMANI: Cow (En_Cow): chews, moos now and then (and when abducted, kicking in the air)
static MaskDisguiseAnims sRomaniAnims = {
    // idle, fidget, walk, run, jump, air, land, ability, hurt, talk, greet
    { &gCowChewAnim, &gCowMooAnim, NULL, NULL, NULL, &gCowMooAnim, NULL, &gCowMooAnim, &gCowMooAnim, NULL,
      &gCowMooAnim },
    0.0f, true, false, // run speed (0: 6), ability plays once, keep root motion
};

// PLAYER_MASK_ROMANI: Cow
{
    OBJECT_COW, MASK_DISGUISE_SKEL_FLEX, MASK_DISGUISE_DRAW_DL37, &gCowSkel,   // object, skeleton type, draw flags, skeleton
    &sRomaniAnims,                                                             // animations
    0.25f, 0.008f, 0.0f, 0, 60.0f, 0.8f,                                       // anim rate, scale, yOffset, pitch, shadow, speed
    NULL, NULL, EnMaskDisguise_CowOverrideLimbDraw, NULL, NA_SE_EV_COW_CRY,     // eyes, mouth, limb override, draw setup, sfx
    { MASK_DISGUISE_ABILITY_HEAL, DO_ACTION_SPEAK, NA_SE_EV_COW_CRY, 0x10, 30, 200, 0, 0, 0, 0 },
    NULL, false,                                                               // limb post-draw, has the revolver
},
```

The animations are picked by what Link is doing (`EnMaskDisguise_UpdateAnimation`):

- **Loops:** idle, walk (below the run speed), run, air, talk (while Link talks to someone), and the ability while
  it lasts. A missing walk falls back to the run and then to the idle sped up; a missing air keeps what was
  playing, so a jump's last frame is held.
- **One-shots**, played over the loops by priority: the ability (if it plays once; highest), hurt (Link loses
  health), greet (right after transforming, not after a scene change), jump and land (leaving and touching the
  ground), and fidget (now and then after 5–11 s of standing still; lowest). Moving cuts fidgets, greetings and
  landings short.
- **Root motion:** each animation's sideways root movement is pinned to where the idle animation's root is, so
  nothing slides the model away from Link (`rootMotion` keeps it).
- **Blends:** a new animation is morphed in from the current pose over the set's `loopMorph` or `oneShotMorph`
  frames (4 by default).
- **Fluid sets** (`fluid`, the Postman): the loop's play speed ramps towards Link's pace with `Math_ApproachF`
  instead of jumping; the body leans into its speed, its starts and stops, and its turns (`leanPitch`/`leanRoll`,
  worked out in `EnMaskDisguise_UpdateLean` and applied in `Draw` about the feet); and the head follows whoever
  Link talks to or focuses on, or the revolver's aim (`EnMaskDisguise_UpdateLook`). The head turn is done the way
  `En_Pm` turns the Postman's own head to Link: in the limb draw, the animated head transform is computed,
  `SubS_UpdateLimb` eases its world yaw and pitch towards the look target (within ±45° yaw and ±30° pitch), and the
  limb is rebuilt from that. The Postman's set uses his jog at every speed and in the air, so his comical round is
  never broken by another cycle; only the sprint ability switches to the flat-out run.

Every animation comes from the character's own object and is one that the vanilla actor with the same skeleton
plays; the comment above each set says where. Kamaro's skeleton has Link's limbs, and vanilla Kamaro dances with
Link's own Kamaro dance, so he uses `MASK_DISGUISE_SKEL_FLEX_PLAYER_ANIM` and Link's animations (streamed with
`PlayerAnimation_Change`, into 16-byte aligned frame tables). Props that the vanilla actors draw themselves are
drawn in limb callbacks: the Postman's cap and mail bag, Anju's chopsticks while she cooks, and the Bomb Shop
lady's bag while she walks or holds it up.

To find a character's assets, open the vanilla actor that draws it (for example `src/overlays/actors/ovl_En_Cow/`)
and copy what its `Init` and `Draw` functions do:

- **Skeleton and animations** come from its `SkelAnime_Init*` / `Animation_*` calls. The names are listed in
  `assets/xml/objects/<object>.xml`; `tools/kit.py object OBJECT_X` prints them from your ROM (`tools/objkit.py`):
  each skeleton's kind, limbs and display lists, the segments its vanilla actor sets before drawing it (textures at 8
  or 9, display lists at 0xC; "self-contained" when none), how tall it stands (`--anim`'s first frame, at `--scale`),
  each animation's frames, the object's size and, with `--scene`, its share of that scene's object space.
- **Segment textures** (`gSPSegment(..., 0x08, ...)` and `0x09`, usually eyes and mouth) go in the eye and mouth
  fields. Anything more involved (environment colour, material animations, the `0x0C` render-mode segment) goes in a
  small draw setup function.
- **Limb tweaks** (hidden props, swapped display lists) go in an `OverrideLimbDraw` function.

Getting the segment setup wrong usually shows up as garbage textures or a crash, so mirror the vanilla actor closely.
Skeletons are limited to `MASK_DISGUISE_LIMB_BUF_COUNT` joints (the cow's tail to
`MASK_DISGUISE_TAIL_LIMB_BUF_COUNT`): `tools/check_game_objects.py` checks every row's skeleton is in its object's XML
and of the row's kind without a ROM, and that its limbs and the root fit with one. Objects are streamed into the actor heap, so very
large objects can fail to load in busy scenes; in that case the error sound plays and Link stays himself.

To add a new ability type, add it to `MaskDisguiseAbilityType` and handle it in `EnMaskDisguise_UseAbility` (on press)
and/or `EnMaskDisguise_UpdateHeldAbility` (while held).

**Tuning.** None of it has been play-tested yet, and these are the values most likely to need it, all in
`sDisguiseInfo` (`z_en_mask_disguise.c`): the model's size and height (the Great Fairy is scaled down from her giant
vanilla size, and the cow slightly); the Gold Skulltula's orientation (it reuses the wall-crawling rotation from the
vanilla Skulltula actor); and the animation choices, a best guess for the Gorman brother, the Postman and the Gold
Skulltula, whose animations are unnamed in the decomp.

## Checking changes without a ROM

**The rules.** Every change keeps these, and check.sh enforces most of them:

- Run `scripts/check.sh` after every change; it must end with "All checks passed". Edits to the decomp's vanilla
  files are saved into the patch first (`tools/kit.py save-patch`: below).
- IDO 7.1 is C89: declarations go at the start of a block, no designated initialisers (write every field in order: an
  omitted field is 0, which is a real id), and static asserts only in `.c` files.
- The allow-lists in the checks (each script's `ALLOWED` and `REVIEWED`: today's exceptions) only shrink: move a site
  onto the kit or the dispatcher, never add a line to get past a check. They must match exactly: a new site fails, and
  so does an allowed one that's gone, until its line is lowered.
- A budget (an overlay's, an object's, a scene's, the sound effects' bytes, the soundfont's, the HUD's slots) is
  raised only on purpose, on its own line, saying why. A new actor's or object's budget is set about 10% above its
  printed size once it's built. The code segment's budget is the one that warns instead of failing ([Memory](#memory)).
- The ROM layout lists every module, overlay, song, object and scene file of the mod's own; every module has a
  dispatcher row (the music arbiter's last); every item, power and form has an ability line; every `// Mod` actor a
  traits row; every save bit a registry row. check.sh fails otherwise.
- An actor table line, its `ACTOR_` id, debug name and defined profile agree, in an unset slot (`check_mod.py`).
- The game's calls that the kit wraps are made only in their kit piece (`check_kit_calls.py`: the table below).
- The patch's added lines reach the mod only through `ModHooks_*` and the registry and kit queries, and keep no more of
  the mod's state in the game's structs (`maskDisguise`, a `mod*` field: `check_hooks.py`, whose `ALLOWED` is empty).
- No table of the game's is read by an item id that can be a mod item's without asking the item registry first, in
  the same statement (`check_item_ids.py`).
- No two of the mod's files define one symbol: the build links them all into one ELF, so an overlay kit's functions
  are static (check.sh fails on a symbol defined twice).
- Each overlay and each object of the mod's own stays under its size budget (`check_sizes.py`); the code segment's
  warns.
- The code segment's own IDO flags have one home, `src/mod_build.mk` (`MOD_CODE_IDO_OPT`): the decomp's Makefile
  (make's own dry run), check.sh's IDO compile and `check_memory.py --static` add the same ones to
  `src/code/z_mod_*.c` and none to a game file, or check.sh fails ([Memory](#memory)).
- The play test reads the game where its headers have it (`tools/playtest/mm.py`'s `LAYOUT`, compiled by IDO), and
  its routes' steps pass against its simulation (`tools/playtest/test_playtest.py`).
- Pieces of Ocarina of Time and Super Mario 64 reach the game only through the fill: a hole, a committed program of
  derived numbers, the patcher; every use of a piece's header asks `ModForeign_Has` of that piece first, and only the
  readers and the fill's tools read another game's ROM (`check_foreign.py`, whose allow-list is empty: [Pieces of
  other games: the fill](#pieces-of-other-games-the-fill)).

**The kit-only calls** (`tools/check_kit_calls.py`). Each of these went wrong when called by hand, so it's made only
in the kit piece that wraps it; anywhere else in the mod's `src/` it fails, the kit's own files counted too where a
rule has an owner of its own:

| The game's call | Use instead |
| --- | --- |
| A sub-camera or a manual cutscene (`Play_CreateSubCamera`, `func_80169AFC`, `Play_ClearCamera`, `Cutscene_StartManual`, `Cutscene_StopManual`, `Player_SetCsActionWithHaltedActors`) | `ModBossCam`, under the director `ModBossCs` |
| A quake (`Quake_Request`, `Actor_RequestQuakeAndRumble`) | `ModBoss_Quake`, or the effects kit's `ModBoss_QuakeEx` (`src/kit/mod_fx.inc.c`) for a sway of its own |
| A distortion (`Distortion_Request`) | The effects kit's `ModBoss_Distort` (ended by its actor, in Destroy too), or the world's warp `ModBossWarp` (`src/kit/mod_boss_warp.inc.c`) |
| A title card (`TitleCard_InitBossName`), or a read of its state (`titleCtx`) | `ModBoss_ShowTitleEx` (or `ModBoss_ShowTitle`), and `ModBoss_TitleShowing` |
| A theme (`Audio_PlayBgm_StorePrevBgm`, `Audio_RestorePrevBgm`) | `ModBoss_PlayTheme`, `ModBoss_EndTheme` or `_EndThemeSeq` |
| The screen's fill (`Play_FillScreen`) | `ModBossFlash`, which gives way to Player's fades |
| The screen's tint (a write to `gPlayVisMonoColor`) | `ModScreen_Tint` |
| A colour filter on another actor (`Actor_SetColorFilter`) | `ModActor_Tint`, `ModLink_Tint` for Link, the effects kit's `ModActor_Burn` for a burning person; a colour that lasts while something holds, never a timer, is `ModActor_ColourBegin` and `_End` from a `drawActor` row (below) |
| Link's cutscene action (`Player_SetCsAction`) | `ModHold_Begin` and `_End`, or `ModBossCam` in a boss's cutscene |
| An object streamed in by hand (`DmaMgr_RequestAsync`) | `ModObjStream` (`src/mod_objstream.h`), or the look kit's `ModLook` |
| A song on the main music (`SEQCMD_PLAY_SEQUENCE` on `SEQ_PLAYER_BGM_MAIN`, `gSaveContext.forcedSeqId`) | The music arbiter (`ModMusic_Want`, `ModMusic_Play`), or `ModBoss_PlayTheme` |
| The main music or the fanfare stopped (`SEQCMD_STOP_SEQUENCE`), a fanfare (`Audio_PlayFanfare`), the music's volume (`Audio_SetMainBgmVolume`) | The music arbiter (`ModMusic_FadeOut`, `ModMusic_Fanfare`) and the boss kit's themes |
| A scene change (a write to `transitionTrigger` or `nextEntrance`) | `ModScene_Go`, or `ModScene_Redirect` for one the game started (`src/mod_scene.h`) |
| Anything drawn on the HUD's display list (`OVERLAY_DISP`, a graphics context's `overlay.p`, a helper handed `&OVERLAY_DISP`) | `ModHud_Hint`, `ModHud_Number`, `ModHud_Icon`, `ModHudMeter_Draw`; the boss kit's bar and card |
| The game's dust and smoke (`func_800B0F18`, `func_800B3030`) | The effects kit (`ModFx_Dust`, `ModFx_DustRing`, `ModFx_Vanish`; `ModFx_Steam` in `src/kit/mod_fx.inc.c`) |
| A raycast or wall test (`BgCheck_Entity*`) | `ModBoss_ProbeGround` and the terrain kit (`src/mod_boss_terrain.h`) |
| Link's animation (`PlayerAnimation_Change` on Player's `skelAnime` or `skelAnimeUpper`) | `ModBoss_PlayerAct` (`src/mod_boss_link.h`), or `ModVehicle_LinkAnim` at a vehicle's wheel |
| The pad (`CONTROLLER1` to `CONTROLLER4`, a game state's `input[]`) | The input arbiter (`ModInput_Claim`, `_Pressed`, `_Held`, `_Stick`) |
| The day's clock stopped or started (`Environment_StopTime`, `_StartTime`) | `ModClock_Hold` and `_Release` (`src/mod_timer.h`), or a fight's `MODBOSSFIGHT_HOLD_CLOCK` |
| An actor frozen by hand (a write to its `freezeTimer`) | `ModActor_Freeze` and `_Unfreeze`, or `ModStatus` for a stun or ice |
| An actor of the mod's spawned (`Actor_Spawn`, `Actor_SpawnAsChild`, `Actor_SpawnAsChildAndCutscene` of a `// Mod` id) | `ModActor_Spawn` (a boss's `ModBoss_Spawn`; `MOD_SPAWN_ALL_ROOMS` for a companion), or a place line |
| A game timer started (`Interface_StartTimer`), or its state written (`gSaveContext.timerStates` and the timer's other arrays) | `ModTimer` (`ModTimer_Start`, `_Stop`, `_Add`) |
| The ocarina's staff opened or its songs read (`Message_DisplayOcarinaStaff`, `AudioOcarina_GetPlayingStaff`, `ocarinaAvailableSongs`, `lastPlayedSong`) | A line of the songs' registry, `ModSong_OpenFreePlay` for another instrument, and the kit's note `ModNote_Song` |
| The scene's light written (`adjLightSettings`) | `ModBossWeather` (`src/mod_boss_terrain.h`) |
| Link moved by hand (a write through a Player pointer to his `world.pos`, `prevPos`, `home.pos`, `velocity`, `speed`, `speedXZ`, `fallStartHeight` or `fallDistance`, by `=` or a `Math_` step on its address) | Link's movement requests (`ModLink_RequestJump`, `_AirVelocity`, `_FallLimit`, `_FallScale`...: "Link's movement requests"), the dash kit, or `ModBoss_MovePlayer` to put him somewhere |
| A dash asked by hand (`ModLink_Dash`) | `ModLinkDash_Try` (`src/kit/mod_link_dash.inc.c`), which makes its checks first ("Link's dash") |
| A sound that loops forever played once with no actor's position and no stop (`check_sfx.looping_sfx`) | At an actor's position, `- SFX_FLAG` each frame it's wanted, or `ModSfx_PlayFor` |
| The old fight flags (`gModBossFight`, `gModSecondFight`), gone | `ModBoss_FightOn()` and the boss's `ModBossFight` |
| The view's projection changed (`G_MTX_PROJECTION`: an actor drawn another shape by hand) | `ModActor_ReshapeBegin` and `_End` (`src/mod_actor.h`), from a `drawActor` row ("Squashed flat") |
| The game's colour filter called by hand (`func_800AE434` and its kind: the hit flash's fog an actor's own filter sets round its draw), or the fog's colour set in the code segment (`gDPSetFogColor` in `src/code/z_mod_*.c`) | `ModActor_ColourBegin` and `_End` (`src/mod_actor.h`), from a `drawActor` row, which give way to the actor's own filter and put the scene's fog back after it ("Squashed flat": the gilded) |
| Player's weapon fields read (`meleeWeaponInfo`, `meleeWeaponState`, `meleeWeaponQuads`, `meleeWeaponAnimation`, `meleeWeaponEffectIndex`) | The swing kit (`src/kit/mod_blade_swing.inc.c`: `ModBladeSwing_Update`, `_Edge`, `_Reaches`) or the blade registry's queries ("The blade registry, and the blade slot") |

**What check.sh does.** `scripts/check.sh` sets up the decomp, then compiles every mod file and every patched file with
the host GCC check and with IDO 7.1, and generates the overlay relocations. Asset headers normally come from the ROM, so
`tools/gen_stub_asset_headers.py` generates stand-ins from the decomp's asset XMLs. They declare every symbol with
plausible types, which is enough to catch typos, wrong types and C89 problems. With a ROM extracted, the real
headers (`decomp/extracted/n64-us`) come before the stand-ins in every include path, so the stand-ins are used only
without one (CI's Check); check.sh then compares them (`gen_stub_asset_headers.py --compare`): every name the mod's
files and the kit's templates use from an asset header must be in the real header too, an enum member with the same
value and a declaration of the same type (typedefs resolved), so a stand-in laxer than the game's can't pass CI's Check
and fail only in the ROM's build.

It also fails on what compiling can't see, each from a script in `tools/` (the rules above):

- `check_kit_calls.py`: a call of the table above made outside its kit piece. Its `KIT_ONLY` calls fail anywhere but
  the boss kit (and `ModHold`'s, `ModObjStream`'s, the music arbiter's and `ModTimer`'s their own files); its `RULES`
  have owners of their own, and the rest of the boss kit is counted with everything else. The HUD rule counts one site
  a function, however it draws (a texture or a filled rectangle); Link's animation is Player's when it's reached
  through `GET_PLAYER`, a cast to `Player*` or any name the file declares a `Player*`; a mod actor's id is found in the
  spawn's argument through a cast or a ternary, or by a name the file sets to one. The lint reads spellings: an id
  from a table, or Link through a pointer not declared `Player*`, still passes, so review still looks for those.
  Today's one site outside the kit is in its `ALLOWED` list: the developer tools' pad on the title screen's Options
  page, which stays (no play state, so no arbiter).
- `check_measured.py` (with a ROM extracted; skipped without): the numbers the kit keeps that were measured from the
  ROM, against its own assets: the kit's flame's size (`MODBOSS_FLAME_WIDTH`, `_HEIGHT`: gEffFire1DL's quad) and a
  warning mark's disc (`MOD_MARK_UNIT`: gCircleShadowDL's texture's half-alpha radius in its vertices' units).
- `check_seals.py`: the sealing scroll's table, `src/mod_seals.def` ("the sealing scroll"): each line read, its name and
  actor once, a known kind, a warp or heart container's place only on a `_LAIR` line; a `MOD_SEAL_KIND_MOD` line for
  every actor of the mod's that begins a fight of the kit's; and `MODBOSSFIGHT_SEALED` handled (on the call's line or
  the two after) wherever a boss or a boss template asks `ModBossFight_Update`. Run on the trial's copy too.
- `check_actor_traits.py`: the actor traits table's rows ("The actor traits table": a `// Mod` actor with none, the
  rows' order, a trait's bit, the stomp's rule, a stand-in without its original's immunities, the flat blades'
  `BREAKABLE`, `BATS` and `BATS_BACK` only where they mean something), and
  `src/mod_squash.def` ("Squashed flat"): at least one filler, a person's line naming a real actor, in actor id order
  with his lines for some params before his line for any (that one, his catch-all, there for every person), and never
  one that can't be squashed (a `NO_STOMP` or `GAME_BOSS` row, an `ACTORCAT_BOSS` profile): its line would never be
  said. The game's people (the census, `--census`: every actor of the game's that offers a talk, `NPC` or `ENEMY` by
  its profile, less the `NO_STOMP`, `GAME_BOSS` and `NOT_PERSON` rows and `PEOPLE_UNPLAYED`'s, each with its reason)
  each have a catch-all, or are in `PEOPLE_UNWRITTEN`, which only shrinks (`new-squash-line --catch-all-of` takes him
  off it); each person's line and gold line are defines of the people's band, a person's gold line `0` only for an
  enemy, and no two of the band's messages alike.
- `check_mod.py`: an actor table line marked `// Mod` that didn't take an unset slot, or whose name, `ACTOR_` id,
  debug name and defined `<Name>_Profile` disagree; a mod message id defined twice, a text id define naming no
  message (or a message nothing names, or an id written by number), and text the game's font can't draw (curly
  quotes, accents: msgenc encodes them without a word). The mod's messages are 0x3E00-0x3EFF, and Tatl's hints on its
  bosses 0x1965-0x19FE (0x1900 plus a hint id), each named by a `MOD_<FEATURE>_HINT_<NAME>` define of the hint id.
  A choice box (`TWO_CHOICE`, `THREE_CHOICE`) must be its message's last box and only one, its choices its last lines,
  four lines at most: the game draws the cursor on the box's last lines (see
  [Conversations and people](#conversations-and-people)). Every line must fit its box: `tools/textkit.py` measures it
  as the game draws it (each glyph `(s32)(sNESFontWidths[c] * 0.75)`, a space 6, from `z_message_nes.c`) and holds it
  to the widest line the game itself has in that box type (`BOX_LINE_MAX`: 201 px in the plain box, 194 in Tatl's;
  the box's own edge is 225 from where a line starts), less 22 in a three-choice message and 16 more on a choice's
  line. Counting characters can't see it: the game's own 36-character lines run from 172 to 207 px. A box type with no
  row, or a code drawn as wide as the game's state makes it (`NAME`, `TIME`...), is refused until it's measured. With
  the ROM's text extracted, check.sh runs `textkit.py --measure ... --check`, which fails when a `BOX_LINE_MAX` row
  isn't the game's widest line any more (numbers only); `--selftest` runs always. Writing text: adding-things.md,
  "Text".
- `check_game_text_ids.py` (with the ROM's text extracted, `decomp/extracted/n64-us/text/message_data.h`; it says it
  skipped without it): the mod's message ids and the trial copy's against the game's, none shared, no game message in
  the mod's ranges (0x3E00-0x3EFF, 0x1965-0x19FE: the game's 0x19xx end at 0x1964), and `MODTALK_TEXT_ITEM_PROMPT`
  (0xFF, the one game message the mod names by number) one of the game's. The game's lines the mod names
  (`src/mod_game_texts.def`): without the ROM, each line's actor one of the game's, its first id named by that actor's
  own source, its name once, and no C file of the mod's naming a game message by number (a box opened or continued
  with one, a `textId` set to one outside the mod's ranges); with it, every id of every line a game message that's one
  box run ending there (no next message in its header, no choice), and `MODTALK_TEXT_PICKED` none (see [A game
  person's talk](#a-game-persons-talk)). Ids only: no game text is printed. And the scene's round trips: a scene
  turned into another (`ModScene_EnterInstead`) anywhere but an `onSceneEnter` row's function, the way back's respawn
  (`RESPAWN_MODE_UNK_3`) named anywhere but `z_mod_place.c`, and `ModPlace_GoReturn` called from a file that asks
  `ModScene_Arrived` (or a macro over it) of no bit a file calling `ModPlace_MarkReturn` carries. An actor whose code
  marks a round trip is a respawn writer to the scene generator (`tools/scenekit.py`'s `RESPAWN_WRITERS`), so a scene
  of the mod's own where it's placed gets its way back as a grotto's.
- `check_hooks.py`: a line the patch adds to a vanilla C file that names anything of the mod's besides `ModHooks_*`,
  the item registry's `ModItem_*`, the registry and kit queries, and an NPC's `Mod<Feature>_Owned()`; and the mod's
  state kept in the game's own structs, read or written in an added line: a field the patch's header hunks add to a
  struct of the game's (a struct the patch adds itself is reached through its field, so its members aren't counted
  again), or any member named `maskDisguise` or `mod<Name>`, counted under its field's name (`.maskDisguise`). Its
  `ALLOWED` list is empty: the disguise's state is its module's (`gModDisguise`) and the hookshot's its kit's
  (`src/kit/mod_hook.inc.c`), neither in `Player` or `ArmsHook` any more. And Link's draw (`LIMB_DRAWS`:
  `Player_DrawImpl` and its three limb callbacks) gains no drawing of the mod's, only the wear kit's calls, nor does
  any `drawLink` row's function (see [Things on Link's limbs](#things-on-links-limbs)). Player's talk handler
  (`Player_ActionHandler_Talk`) adds only `ModHooks_TalkStart`, and no added line in a game actor's overlay names the
  item registry (a person's words are the onTalk rows': [A game person's talk](#a-game-persons-talk)). Every point of
  the dispatcher is typed (`ModHook_<point>`), hosted (`MODHOOK_FN`) and called, its host from an added line of the
  patch or from the mod's own code, and a host with a place of its own (`HOST_LINES`: `ModHooks_OnSceneEnter` in
  `Play_Init`) from an added line in that function.
- `check_voices.py`: a game person's talk. The onTalk rows not the squash's, the item registry's, then the voice
  module's; a line of `src/mod_voices.def` not `MOD_VOICE(NAME, person, when)` (its name upper case and its own, its
  person an actor of the game's that isn't `NOT_PERSON`, its `when` NULL or a query `z_mod_voice.c` includes) or
  without its table (`sVoice<NAME>Lines`, `_Conds`, `_Flags`), a table without its line, an EVENT stepping anything but
  `MODVOICE_STEP_THEIRS`; a line of `src/mod_reactions.def` whose person, item, flag, text or how isn't one; and the
  reactions' old hook (`ModItem_NpcReaction`, `MODREACTION_ENDS`) named anywhere.
- `check_blades.py`: the blade registry's lines (`src/mod_blades.def`): each line's columns, line 0 his own sword, at
  most `MOD_BLADE_MAX`, append only against git's `HEAD`, its item, owner, icon and name (a mod blade's written by a
  blade module in `tools/gen_item_textures.py`'s `BLADES`), flags that make sense together, its looks wears, its
  numbers in range, its hit source a blade's, its effects' actors (`fxFlat` only on a line that flattens, never its
  `fx` too, no actor two lines', each a `blade_fx` actor keeping the template's rules); every file reading the lines
  naming their columns in order; no file of the mod's but the registry's naming the game's swords or writing its RAM
  (`gModBlade`) (see [The blade registry, and the blade slot](#the-blade-registry-and-the-blade-slot)).
- the generated files: each generator, given a path, writes only there (check.sh watches every file of the mod's
  tree while they run), every file headed "Generated by tools/..." is checked by its script, and every generator is
  (see [The generators](#the-generators)).
- `check_item_ids.py`: a table of the game's read by an item id that can be a mod item's (a C button's, the pause
  menu's cursor, name and equipping, the pouch's shown item: directly, or through a variable given one) without a
  branch to the item registry in the same statement (`ModItem_*`, `MOD_ITEM_IS_OWN_ID`). The mod's ids are past the
  end of every such table (see [Fresh item ids](#fresh-item-ids-and-old-saves)). The reads shown safe another way are
  in its `REVIEWED` list, each with its reason. And the blade slot's pause ids (`MOD_BLADE_PAUSE_ID`) are read only by
  the blade registry: the pause menu's item page reads the slot's cursor item through it.
- `check_forms.py`: a switch of the game's on Link's form with no case for the Fierce Deity and no default that does
  something, or a table read by his form less one with no test of him (he's form 0: it reads before its start), unless
  it asks whom the game's people take him for, `ModAbility_SeenForm` (his form line's `MOD_SEEN_AS_HUMAN`, the
  ability registry). The ones where nothing for him is fine are in its `REVIEWED`, each with why, a list that may only
  shrink (the dogs, Tingle, the Goron gatekeeper, the postman's counting game: a fix of any is a play change).
- `check_places.py`: a line of the scene additions table that names a scene, actor, object or entrance the game
  hasn't got, an object not its actor's profile's, a field its kind doesn't read that isn't 0, a condition asking what
  a place can't (another scene, a room, a boss's stage), exits out of their range or sent twice, two lines changing one
  entry, a solid piece's params that don't name a line of `src/mod_solids.def`, a switch flag or a place flag's row,
  an enemy's (`MODENEMY_PARAMS`) that don't name one of the game's drop tables, a switch flag or a place flag's row,
  or say how it stays dead but by the kit's names (`check_scenes.py` asks the same of an enemy in a room's actors),
  more SKIP and REPLACE lines for a room than `UNDO_MAX`, an actor whose profile names a sub-keep
  (`GAMEPLAY_DANGEON_KEEP`, `GAMEPLAY_FIELD_KEEP`) in a scene of the mod's whose description's keep isn't it (and in a
  game scene not loading it, with the ROM); with the user's ROM extracted (locally, and
  `scripts/build.sh` runs it after extracting), a line in a room the scene hasn't got, an ADD or REPLACE not standing on
  the scene's floor (or on an exit's, a void or water) unless it's `MODPLACE_OFF_GROUND`, a DOOR not on flat dry
  ground with room before it, an EXIT the scene's floors and actors don't name, a SKIP, REPLACE or TRANSITION that
  doesn't name exactly one entry, and a SKIP's or REPLACE's half-days that never meet its entry's; a DROP line whose
  actor isn't an enemy by its profile, whose drop isn't the pickup with a row of its table by name (each row's name its
  place), whose condition isn't `MODCOND_NOT_ITEM` with the row's item, a second one in a scene, and with the ROM one
  whose enemy is no entry of the room's (or ADD line's) at its place; a condition's quest step not named by
  `MOD_QUEST_FLAG` (see
  [Places](#places-the-scene-additions-table); writing a line: adding-things.md, "A dungeon change");
  `tools/test_places.py` tries those checks on a made-up field, and with the ROM on bad lines picked from its scenes.
- `check_encounters.py`: the boss kit's encounters and arena spots (`sEncounters` and `sBossSaves` in
  `src/code/z_mod_boss_spawn.c`, `sArenaSpots` and the `MODBOSS_SPOT_*` defines): a line naming an actor, scene, when,
  place or flag the kit hasn't got, an ALWAYS line its condition never ends, a NEAR or ACROSS line with no radius, a
  SONG line's song no song's (an `OCARINA_SONG_*` or a line of `src/mod_songs.def`), an AFTER_STORY line with no story,
  a story asked with no `sBossSaves` line, a `_SPOT` line with no place of its own, save lines out of their places or
  past `MODBOSS_SAVE_MAX`, a `MODBOSS_SPOT_*` with no row of `sArenaSpots`; with the ROM extracted, a spot or a placed
  line not on ground the kit takes (`ModBoss_IsSafeGround`), a spot with a wall in it, an ACROSS circle off the floor
  (see [Boss encounters](#boss-encounters-spawning-triggers-and-what-a-fight-remembers); its rules: boss-kit.md,
  "The rules every boss keeps").
- `check_scenes.py`: the mod's own scenes' list, their descriptions and files (a description that doesn't make a
  scene: a path's point or a spawn with no floor under it), their exits and the place lines leading into them, two
  walls back to back closer than Link's push (`scenekit.LINK_PUSH`), a linked path list read back short, their
  objects (headers first, linked on their own) and the game's tables with a scene in them (see
  [Scenes of the mod's own](#scenes-of-the-mods-own); its rules: adding-things.md, "A new room").
- `check_scene_binary.py`: the scenes' binary backend (`tools/binkit.py`, `scenekit.scene_files`) byte for byte what
  IDO makes of the same C, linked as the spec links it: the template's scenes, the trial's three, the Zelda maker
  runtime's four stand-in halls and `tools/test_binkit.py`'s scene that has every part, lit and baked; `--gbi`, the
  backend's display list macros the decomp's own; `tools/test_binkit.py` alone, its C's rules (see
  [Scenes of the mod's own](#scenes-of-the-mods-own), "Its files as bytes").
- `check_objects.py`: the mod's own objects' list (`src/mod_objects.def`: names, ids, each line's model an object's,
  its file and header and nothing else in `src/objects/`), every imported model's description (its file the user's
  own, in `assets/models/`, and what it goes into there), and the objects themselves (data only, naming nothing outside
  itself, every global named after it, linked on its own at segment 6; the game's object table compiled with the lines
  holding each at its id). See [Imported models](#imported-models-and-objects-of-the-mods-own); its rules:
  adding-things.md, "An imported model".
- `test_models.py`: the model importer's own tests on models it makes (`tools/modelio.py`'s readers, `tools/texkit.py`'s
  texture formats, the import and each of its refusals, painting, and `check_layers.py` on a head with an eye laid
  over it, painted in and stood off).
- `check_layers.py`: no model lays a face a hair over another. In each display list of every model file under `src/`,
  and of the templates' models as `tools/kit.py templates` writes them (with the lists it calls: a skeleton's limbs, each drawn in its own frame, aren't checked against each other), no
  two triangles of different materials (primitive colour and render mode) turned the same way (within 30 degrees)
  lie over each other closer than a twentieth of their size where the outer one shows (seen from some way round the
  model); a size is measured across (twice the area over the longest span), the overlap's or the smaller triangle's.
  Why and the fixes: [The generators](#the-generators), "Painting"; its rules: adding-things.md, "A model".
- `test_save_migration.py`: the save area's migration (`src/code/z_mod_save.c`, `ModSave_OnSaveRead`) built with the
  host's GCC against the mod's own headers (`mod_item.h`, `mod_save.h`, the game's item ids) and a stand-in
  `SaveContext`, and run on every item id (0 to 255) in every C button of every form and in a bottle slot, on files of
  every version: only the seven borrowed ids change, each to its item's own (its C slot kept), and the Great Fairy's
  Sword comes off a C button; then version 2's step over every mix of its old bits, and version 3's over the katana's
  old bit, the blade chosen and every mix of the Great Fairy's Sword on the twelve C buttons. Nothing else in the file
  moves, the version becomes `MOD_SAVE_VERSION`, a second read changes nothing, and a file at the version is left as it
  is (see [The save](#the-save-the-flag-registry-and-the-mods-save-area)).
- `test_input.py`: the input arbiter (`src/code/z_mod_input.c`) built with the host's GCC against stand-in headers (the
  buttons' bits and the do-action labels from the decomp's own) and played frame by frame: claims under a higher
  owner's refused and Player's copy stripped, a held button and the stick read only by the owner that has them (this
  frame or the last finished one, never once another has claimed it or used it up), `ModInput_GameMay` waiting on any
  claim or take, the idle claim of A only where Player's own A would roll, attack or put away (a held jump's only where
  it would roll or do nothing, the running roll outdoors too, never the lock-on's jump attack), `ModInput_IdlePressed`
  never while another owner claims or takes A, and a scene start forgetting it all (see [The input
  arbiter](#the-input-arbiter)).
- `test_link_moves.py`: Link's movement requests, contacts, falls and dash (`src/code/z_mod_link_move.c`, a file of its
  own for this) built with the host's GCC against stand-in headers (the ground and ceiling flags, the actor
  categories, the collider shapes and Link's forms from the decomp's own) and played as the game plays Link's part of
  a frame (the collision pass, `frameWorld`, the frame's asks, Player's update between `ModLink_MoveStart` and
  `_MoveEnd`): a jump of 3 heights rises 3, a held one's tap heights (printed), stomps and bumps on bodies and solids,
  a body that rose into his feet never a stomp, a low body and tucked feet, a body of three spheres touched once, two
  stomps in one window, bosses and `NO_STOMP` never, the bounce and `ModLink_StompBounced`, the window through
  stopped time, scaled falls and a fall begun again, the fall landed from its peak (a high jump landing where it
  began, a bounce beginning it again), and the dash and blink (see [What Link lands on and
  bumps](#what-link-lands-on-and-bumps)).
- `test_blade_checks.py`: the flat blades' check rules (phase 3's kit) on faults it plants in a scratch copy or on
  lines it makes up, the mod as it is passing each: `check_blades.py`'s readers naming the columns, its lines'
  effects' actors, an effects' actor rendered from `blade_fx.c.in` (passing) and with its category, its going test
  or its traits row's time-stop exemption planted (refused), and the registry's RAM written outside it;
  `check_kit_calls.py`'s weapon fields; `check_actor_traits.py`'s flat blades' traits.
- `check_game_objects.py`: the game's skeletons the mod draws (the disguise table's rows, each `SkelAnime_Init*` on a
  named skeleton): in their object's asset XML, of the kind their row or call draws, a `LIMB_MAX` passed the
  skeleton's; with the user's ROM, their limbs and the root fitting their joint tables, and the stand-in headers' enum
  agreeing. `test_objkit.py`: `tools/objkit.py`'s readers on an object it makes.
- `test_romio.py`: the readers of other games' ROMs (`tools/romio/`) on data it makes with tiny encoders of its own:
  Yaz0 and MIO0 both ways, the three byte orders and a file table, the display-list walker's records and each of its
  refusals, a program written, read back, checked and applied (and each thing `check()` refuses), the packer on an
  object with a skeleton, collision and a second source (the piece drawing what its sources draw), a room packed
  against its scene's piece, OoT's headers and collision fields, the Fast3D walker's records and refusals, and Mario
  64's formats (a geo layout using every command, a body from it, and a small ROM of level scripts, segments, an
  animation table and a sound bank read whole). With the user's Ocarina of Time ROM (`MOD_OOT_ROM`, or a path given)
  it checks the Temple of Time's and adult Link's numbers and packs, applies and audits the proof piece; with their
  Super Mario 64 ROM (`MOD_SM64_ROM`) Mario's (20 parts, 752 high-poly triangles, 209 animations, the voice bank),
  printing numbers only; without them it says what it skipped (see
  [The readers of other games' ROMs](#the-readers-of-other-games-roms)).
- `check_songs.py`: a song of the mod's (`src/mod_songs.def`) whose notes are a song of the game's, one inside it or
  it inside one, or another line's either way (the game's read from its own table of buttons, `gOcarinaSongButtons`),
  fewer than five or more than eight (but one of the Termina Field wall's songs of Ocarina of Time's as itself); an
  untaught line taught by a call or a talk's line, or its notes spelled by a message of the mod's or the README;
  whose learned flag isn't a `keep` place flag; whose warp leads to a spawn its
  scene hasn't, or whose module's function isn't its module's (see
  [Ocarina songs of the mod's own](#ocarina-songs-of-the-mods-own); its rules: adding-things.md, "An ocarina song").
  And a line of `src/mod_game_songs.def` whose song isn't one Link plays in free play, whose scene, warp, module,
  `when` or text isn't real, whose `does` doesn't fit its columns, or that a line before it hides (the same song where
  it holds too, with no `when`); each one's ability line (`MOD_ABILITY_GAME_SONG`, `check_abilities.py`).
- `test_anim.py`: the skeleton kit's own tests (`tools/animkit.py`): a small model of the game's `SkelAnime` run on the
  C it writes, drawing what glTF's skinning draws at every frame, and each refusal (see
  [Skeletons and animation](#skeletons-and-animation)).
- `test_fill.py`: the patcher's own tests (`tools/fillkit.py`, which makes the game from the player's own Majora's
  Mask, Ocarina of Time and Super Mario 64 ROMs and the .bps, and is shipped as `mm-mod-patcher.py` and the browser page
  `tools/templates/patcher/mm-mod-patcher.html`), on ROMs it makes up: the Yaz0 and MIO0 decoders against hand-made
  streams and tiny encoders, BPS with all four actions and its CRC refusals, the CIC-6105 header checksum against
  ipl3checksum, identify on swapped headers and other releases, the fill table (its byte layout is fillkit's docstring)
  and the programs round trip, the interpreter's refusals (a write twice or nowhere, a reloc off a copy, put32 over its
  budget, a reloc into another piece's segment without its base, a base op on a segment the map hasn't), a table of
  another format or with an op kind it doesn't know refused by name, never skipped, a scene's two pieces (a scene file
  and a room reading it through segment 2) filled at their offsets of their files and their based words checked, a
  piece at an offset with no base refused, the fill partial and idempotent with another revision's files gated by
  range, and the player's paths.
  `--static` (its own line) holds fillkit to its import allow-list (`ALLOWED_IMPORTS`: the standard library Pyodide
  has, never a file of the mod's) and Python 3.9's syntax; check.yml also runs the tests on a real Python 3.9 and the
  page's Python entry under the pinned Pyodide with node (`tools/test_fill_page.js`), against the command line's game.
- `test_download_rom.py`: CI's ROM fetcher (`tools/download_rom.py`) never prints a link, on made-up links and with no
  network: one that isn't a web link (no scheme, another scheme, a space) refused before any fetch, and every way a
  fetch fails (an HTTP status, the network's words, urllib's errors whose text holds the link, a broken .zip) told by
  its kind, never with the link.
- `check_foreign.py`: the pieces of other games (see [Pieces of other games: the fill](#pieces-of-other-games-the-fill);
  their rules: adding-things.md, "A piece from another game"). `src/mod_foreign.def`'s lines append only against git's
  HEAD (a line's place is its id and its mark); each piece's
  description, program and header there, the program and header headed "Generated by", the program parsing and
  passing fillkit's checks (its `put32` budget; every gated range and source 64 bytes or more, `RANGE_MIN`: a committed
  sha1 of a few bytes would give them away, so the packer widens a short read's range), its size its line's and its own segment in its map, the header only
  `FOREIGN_<NAME>_*` integers inside the piece; nothing stray in `tools/fills/` or `src/foreign/`. The call rule: each
  use of a `FOREIGN_` define sits in a `.c` function that asks `ModForeign_Has(MOD_FOREIGN_<NAME>)` of that piece
  before the use (an allow-list that only shrinks, empty; `--selftest` tries it on made-up files), and one rule, never
  an allow line: a scene of other games' pieces names its own pieces' defines at file scope in its generated files,
  guarded by the scene's entry. A scene's pieces: its target a scene of the mod's own whose ForeignScene names them in
  order, as their description does; one game; each program's own segment based on itself, a room's segment 2 on its
  scene file's piece; each hole the last line of its file, of its line's size (`--selftest` tries these on a made-up
  mod). The spec: the holes (a scene's file and its rooms' too) and the fill table uncompressed, every other object
  and scene still compressed. `MOD_OOT_ROM` and `MOD_SM64_ROM`
  named only by the readers and the fill's tools (`READERS`). With a built ROM: its fill table the committed one, every
  hole inside its file, and the ROM's room within 64 MiB (`tools/mod_memory.py`'s "The ROM:" line). The programs
  against the ROMs themselves are the build's (`tools/foreign.py verify`), with them only.
- `check_shops.py`: a shopkeeper's stock (a `ModShopItem` table) whose game item (`GI_*`) doesn't have its line's
  model in the game's get-item table (`z_player.c`'s `sGetItemTable`: its `OBJECT_GI_*` and `GID_*`, or 0 and
  `GID_NONE` for none), one of the mod's that isn't `0, GID_NONE`, an item that's neither, or an item's box that isn't
  a three-choice box (see [People's hours, paths and shops](#peoples-hours-paths-and-shops); its rules:
  adding-things.md, "A shopkeeper"); the template's stock for its models, the trial's whole.
- `check_sizes.py`: each actor overlay's size, the mod's part of the code segment, each object of the mod's own (as it's
  linked at segment 6: a look streamed into the actors' heap beside its actor's overlay) and each scene of the mod's
  (its files together), against a budget; the quest log measured as the trial compiles it, with a quest in its table (with
  `src/mod_quests.def` empty, as it ships, IDO leaves out the code behind its count). An overlay or a scene past its
  budget fails; the code segment past its own warns (a WARNING with how far over, the measured headroom and what's at
  risk) and check.sh passes: see [Memory](#memory).
- `check_quests.py`: the quest log's quests and the minigames against the save (no more lines than it keeps, less the
  trial build's last of each), a quest's name, steps and their messages, and every `MOD_QUEST_FLAG(quest, step)` in
  `src/` a quest of the list and a step it has (see [Timers, minigames and the quest
  log](#timers-minigames-and-the-quest-log); their rules: adding-things.md, "A minigame" and "A quest, and the
  journal").
- `mod_memory.py --check`: the memory budget's vanilla numbers (the RAM map, the object spaces, what every scene
  takes) against the decomp's own tables and sources; `check_memory.py --selftest`: the CI build's account of its
  map, on a map in GNU ld's own format (see [Memory](#memory)).
- the ROM layout: every module, actor overlay, data file and song in the spec, and no data file compressed (see
  [The ROM layout](#the-rom-layout-and-the-text-table)).
- the scaffolding's templates (`tools/templates/`): `tools/kit.py templates` fills each in with a stand-in name and
  actor id (an actor of every kind, a boss in the open and one in a room, a puzzle or event, a solid piece with the
  kit's Block shape, a module, and a line of each kind in the scene additions table and one placing a solid piece,
  checked by `check_places.py` too, a scene from `scene.py.in` with the game's scene tables holding it, a line of each
  kind of ocarina song in the songs' and the ability registry, checked by `check_songs.py` too, and a song's teacher)
  in a temporary directory, with a file that
  uses every general name of `src/mod_event.h` once (`src/mod_boss_names.h`'s part 1 and its own), and one of
  `src/mod_enemy.h`'s (part 2), and one of `src/mod_talk.h`'s (part 3) (an enemy's template, and a place
  line of an enemy with its params, are among them), and they're compiled like the mod's own files (GCC, IDO 7.1, an
  actor's relocations), so a template or a name can't rot;
- the imported models' templates: `tools/kit.py templates` also imports a stand-in crate and statue (made by
  `tools/trial/trial_models.py`) as an actor's own model, an object of the mod's own (its file, its header and a
  stand-in list naming it, searched first), a solid piece's shape and a room, and they're compiled with the rest; the
  stand-in object is linked on its own at segment 6 and the game's object table compiled with it holds it at its id.
  And the skeletons: an actor of every kind whose template animates one with a rig in its overlay, and a prop
  animating the trial's flower as a second stand-in object (compiled, linked at segment 6, in the object table).
- the conversation kit (6.3): the person template (`npc.c.in`, its texts, hint and place flag as stand-ins, its model
  written by `person.py.in` rendered) and a file that includes `src/kit/mod_talk.inc.c` on its own with every name of
  `src/mod_talk.h` used once (read from the header, as `mod_event.h`'s are), a line of each kind in its table,
  compiled with the rest; and hours and shops the same way: the person template with hours or a shop, and the
  schedule and shop kits on their own with every name of theirs, a shop's stock past its table (`MODSHOP_STOCK_MAX`,
  the template's `static_assert`) failing to compile;
- `tools/kit.py list all`: each of its lists still finds what it shows in the files it reads, so the docs, which
  point at them rather than copying the lists, can't go stale with them.
- `check_doc_refs.py`: every pointer to a doc's section (a path to a `.md`, a comma and a quoted heading, in code,
  scripts, templates and docs) names a heading that file has, or its start, and every relative link between the docs
  finds its file and `#anchor`.
- `check_manual.py`: the player's manual (`docs/guide/`) has an entry, with its side, for every line of the mod's lists
  of things the player meets and every boss of the mod's, and one following each feature section of the README, its
  sum stamped (a section changed since fails until its entry is updated and `tools/kit.py manual --stamp` run); no stub
  of the kit's left unwritten, its slots in place, its pictures known, the booklet page building
  (`tools/booklet.py`), and no untaught song's notes in it ([adding-things.md](adding-things.md), "The player's
  manual"). With `--commits FROM TO` (CI's check workflow, on every push) it holds each pushed commit that changes
  what the player meets to changing the manual too, or to a `Manual: <why>` line in its message.
- `check_sfx.py`: the mod's own sound effects: each line's sound written, sequence 0 with the patch's lines and none of
  the mod's the game's own byte for byte (and its fonts), and with them every `NA_SE_MOD_*` the same in sequence 0 as
  in C, each one's entry in its bank's table its channel, the banks within sequence 0's reach and its bytes within
  `seqkit.MOD_SFX_MAX` (the trial build's room kept: "The audio heap, measured"), no C of the mod's playing an id of
  the enemy and voice banks' gap; the instruments' samples
  mono 16-bit, at most 10 seconds, and every WAV in `assets/audio/samples/Mod/` an instrument's. Then the mod's
  soundfont, when it has one, built with the decomp's own tools (sampleconv, sbc, sfc, IDO) and held to the audio
  heap's room for it, in the mod and in the trial's copy (see [Sound effects and the mod's
  soundfont](#sound-effects-and-the-mods-soundfont); its rules: adding-things.md, "A sound effect" and "An instrument
  of the mod's own").
- the play test's layout (`tools/playtest/mm.py`): every offset and number it reads the game's RAM by, written as C
  expressions, compiled by IDO against the decomp's headers and compared (in the trial's copy too, with its scenes'
  ids and entrances, and its person's text ids against the messages new-text wrote for them, its greeting a
  three-choice box), and the play test's own tests (`tools/playtest/test_playtest.py`: its reading of the game on a
  RAM of its own, both routes against a simulation of what each step waits on, the simulation's get-item text ids
  against `z_player.c`'s get-item table and, with the ROM's text extracted, its box breaks against the game's
  messages). See [The play test](#the-play-test).

With a ROM built (`scripts/build.sh` runs it after compiling, check.sh when `decomp/build/n64-us/mm-n64-us.z64` is
there; CI's Check has none and skips it), `tools/check_rom_files.py` compares the built ROM's files with the base ROM's
by name (the base's names from the decomp's `baseroms/n64-us/segments.csv`, the built one's from its preprocessed spec,
each dmadata where the game reads it). A file of the game's must be byte for byte the base's but where a rule explains
the difference: a scene's room lists name the same rooms with the same sizes (each room's address moved, since the
mod's files come before the scenes), a word that's a RAM address in both is counted (a pointer into the code segment,
which grew), each of the game's sequences but 0 (the mod's sound effects, `check_sfx.py`'s) and each of the game's
messages is found by its symbol in the built map or object at the offset the base's order gives, and Audiobank and
Audiotable may grow only past their base (the mod's soundfont and samples come last). Code, boot, makerom, dmadata and
the overlays aren't compared byte for byte: they're the patch's and the relinker's (every overlay moves), which the
compile checks cover, but an overlay the patch doesn't touch must keep its size, which catches a stray edit. Every file
added must be a line of a `spec/mod_*.inc`, and none of the game's may go. It prints names and numbers only; its rules'
own test (`tools/test_rom_files.py`, on two tiny ROM images it makes) runs with no ROM.

The scans of the mod's source (`check_kit_calls.py`, `check_mod.py`, `mod_flags.py --check`) skip only a generated
`*.inc.c` (headed "Generated by tools/", checked against its generator instead): a hand-written one, an overlay kit in
`src/kit/`, is read like any file, and `check_kit_calls.py` reads the trial's copy too (its actors are the templates').

The `ALLOWED` and `REVIEWED` lists match exactly and only shrink (the rules above).

`scripts/setup.sh` won't reset the decomp's vanilla files (it does when the patches change) while they have edits the
patches don't: save them with `tools/kit.py save-patch`, or drop them with `scripts/setup.sh --discard`. It keeps the
diff it applied in `decomp/.mod_patches_applied.diff` to tell, and the list of what it copied in
`decomp/.mod_copied_files`, so a file renamed or deleted in `src/`, `assets/` or `spec/` loses its old copy. It copies
everything of `assets/` but the models made in Blender (`assets/models/`), which only the importer reads (the decomp's
Makefile would take their PNGs for textures of its own).

## The play test

check.sh compiles everything but runs none of it: without a ROM, check.sh and the play test's simulation
(`tools/playtest/test_playtest.py`) are what there is; with one (README.md, "Install"),
`scripts/build.sh` and `scripts/playtest.sh` build and play it locally, the trial in a scratch clone. The play test
(`tools/playtest/`, `scripts/playtest.sh`) boots the ROM the build made in an
emulator, plays a route and reports numbers and pass or fail, in every CI build (docs/github-build.md, "The play
test"), and locally: `scripts/playtest.sh` (the normal route, on the ROM `scripts/build.sh` left), `scripts/trial.sh`
(the trial route, built and played in a scratch copy of the checkout, only its report brought back into `out/trial/`)
and `scripts/measure.sh` (the memory measurement: "Memory" below).

Writing a step (each waits on the game's own state through `mm.Game` at `LAYOUT`'s offsets, with a budget, never on a
count of frames alone; a new thing gets a step in the trial's route; a known emulator issue is a named skip) is
adding-things.md, "A step in the play test". What a CI run publishes (numbers and pass or fail only, its frames only
with the opt-in `play_test_frames`) is docs/github-build.md, "The play test". Below is how it works.

- **The emulator** is mupen64plus's core from Ubuntu 24.04's own packages (`libmupen64plus2`, `mupen64plus-rsp-hle`,
  pinned in the workflows), driven through its C front-end API from Python with ctypes (`emu.py`), with three plugins
  of the mod's own in C, built against the core's headers by `scripts/playtest.sh`: a **headless video plugin**
  (`video.c`), which draws nothing but ends every display list with the RDP's interrupt (with no video plugin the core
  never raises it, and the game's scheduler waits for its first frame forever, `sched.c`'s `RDP_DONE_MSG`), and an
  **input plugin** (`input.c`): controller 1, whatever the harness last set, and an **audio plugin** (`audio.c`):
  measured, unheard. Each buffer the game hands the audio interface (mixed into RDRAM by the high-level RSP) is
  measured as it's handed over (samples, sum of squares, peak, zero crossings) and its last ~2 s kept as mono samples
  in a ring in memory; nothing is played and nothing written to disk. Every checkpoint carries the level since the one
  before (`sound`: rms and peak of 16-bit samples, in playtest.json and playtest.md's checkpoint table), the report the
  route's (`sound`), and a route silent from start to end fails (a `sound` failure: the audio heap's pools run close to
  empty, so a later sound or instrument could silence the game and no state check would see it). A step listens with
  `Runner.heard(frames, freqs)` (`yield from`): the level over those frames and, with `freqs`, each frequency's energy
  (Goertzel's) over the window and by quarter; the trial's chime notes its four notes' energy that way, numbers only
  (the scene's music is in the mix, so they pass or fail nothing). The self-test's `selftest-audio` plays a square
  wave through the audio interface (`boot.s`, R and Start) and checks the plugin's rate, level, crossings and pitch.
  Each run starts from nothing: a fresh config and save directory (the Flash save empty), the ROM's save
  type set to **Flash RAM** (a modded ROM is unknown to the core's database, which would give it a 4 KB EEPROM), the
  recompiler, no speed limit.
- **Frame by frame.** The core calls the harness once a display list, on the emulation thread, before the next one
  starts (`M64CMD_SET_FRAME_CALLBACK`): a frame the game drew, about 20 a second of game time in play (its frame rate
  divisor 3), 60 in the menus. The harness reads the game's RAM there and sets the next input, so a route never races
  the game. A watchdog on the main thread ends a run whose frames stop.
- **Only a finished update** (the user's decision, "read only at a frame's end": no check gets looser, each sees
  finished frames; a frame's update is what's finished, as below). The callback comes as the RSP starts a frame's
  display list, and when frames run late the game is already inside its next one. A read inside that frame's update
  lands on a world half moved (an actor's position moved by `Actor_MoveWithGravity`, its floor not yet
  `Actor_UpdateBgCheckInfo`'s: a boss read standing off his floor), so it's **deferred**: nothing is evaluated, no step
  moves on and the pad stays as it is, and the next callback out of an update is read instead; only the crash check and
  the frame count's hang watch run on every callback. `mm.Game.frame_phase` tells where the callback came: in play,
  `Play_Main` clears the game state's `gfxCtx` for the whole of `Play_Update` and puts it back for `Play_Draw` (its own
  mark: "update"); with it back, a display list whose head doesn't follow its `gSPEndDisplayList` is a frame whose
  picture is still being drawn ("draw": its update done, `Graph_SetNextGfxPool` having put every head back at its start
  and `Graph_ExecuteAndDraw` ending each list only once the update and the draw are done), every list ended is a frame's
  end ("end"). Another game state (the menus) has no such mark, its update and draw interleaving: its lists still being
  built is "update". No game state or graphics context (booting, a state changing) says nothing and is never deferred. A
  "draw" read is read (each one counted), never its display lists' fill (`Game.gfx`, which needs every list ended):
  deferring those too leaves whole stretches of a fight unread (in the third boss's every callback comes mid-draw for
  seconds at a time, and his climb and leap went by unread). So a step's frames and its waits' budgets count frames
  read, each still one game frame: a deferred read is a game frame that goes by unread, and a wait spans that many game
  frames more. Each route's report counts them (`emulator.deferred`, `deferred_run_max` and `read_mid_draw` in
  playtest.json, a line under playtest.md's title; a step's own as its `deferred`), and 200 in a row (`DEFER_MAX`:
  nothing could be read) fail the run as the harness's. A step that must answer the game in its very next frame asks
  `Runner.after_deferred` (the reads deferred right before this one): the fire power's tree, whose World is raised the
  frame the roll meets the trunk, is set up and rolled into again (`TREE_WORLD_AGAIN`) when that frame went by unread,
  its check unchanged; and one that judges a single frame it may not have read counts it back from the game's own
  numbers (the third boss's dive ring as he landed: its frames left at the dive's last read, less the game frames to his
  landing, his state's own `stateTimer`; an animation's frame read against the frame the game is on, `skel_followed`:
  moved on from the read before by the game frames that went by, however many went unread, each `playSpeed` times the
  game's update rate, `framerateDivisor` / 3, never a count of distinct frames that a loop's wrap under unread frames
  would cut short, as the companion's float and the template's character are read; and a short sound that's the proof,
  the disguise's error sound at a refusal for room, pressed again when the press's frames went by deferred and it went
  unheard). A press of a button let go in the same read by the press before waits a frame let go first (`Runner.press`):
  held straight on again, the game would see one press, as a wait over at the first read after a press (one that came
  after a deferred read's game frame) can leave it. The simulation reads one game frame in `MID_FRAME_EVERY` (47) inside
  its update, the first boss off his floor there, and one in `MID_DRAW_EVERY` (13) mid-draw, and proves a harness that
  evaluates the update's reads fails as CI did.
- **The seed.** So the harness is frame-locked: one step of a route is one game draw, whatever the machine's speed,
  and load changes nothing in the game (runs with the jitter off, idle and under load, are identical in every
  number). What varies between runs is the core's
  own **interrupt jitter** ("Randomize PI/SI Interrupt Timing", on by default: the PI's and SI's interrupts a little
  late by libc's `rand()`), which the core seeds from the time as a ROM starts. The input plugin seeds it again with the
  run's own seed as the ROM opens (`harness_seed`, then `srand` in its `RomOpen`, which the core calls after its own
  `srand`), so **the same seed plays the same run, frame for frame**: `scripts/playtest.sh --seed N`. A run without
  `--seed` gets a fresh one (CI keeps its variety: the jitter is what finds a timing-sensitive step), recorded in
  `playtest.json` (`emulator.seed`); a failure's report, its summary and its verdict
  print the command that plays it again (`reproduce: scripts/playtest.sh --seed N`). The same seed is the same run
  only on the same ROM: the play test prints its ROM's sha1 first. CI builds under Ubuntu 24.04's Python 3.12; a
  build under Python 3.13 links some of the code's `.bss` in another order, so its ROM differs and a CI seed plays
  another run there. To play a CI failure again, build in a copy with `python3` 3.12 first on `PATH` and
  `decomp/.venv` made by it (`make venv` in `decomp/`), and check the sha1 matches CI's. `--no-jitter` turns the
  randomizing off for a fixed baseline (the seed unused). A timing-sensitive step is tried over several seeds, never
  under load (adding-things.md, "A step in the play test").
- **A step on its own, over several seeds.** `scripts/playtest.sh --list` prints a route's step names; `--only
  'name,name'` (a name, or the start of one; a name with a comma of its own is read whole) runs only those, with the
  start (the boot to South Clock Town, about 1,570 frames: every step starts from it), the steps each needs run first
  (`Step(..., after=...)`: the trial's floor switch after its dungeon, its chime after the switch and the soundfont's
  step) and the memory route's story put back; and `--repeat N` (seeds 1 to N, or `--seeds A..B`) runs it in a fresh
  process per seed into `<out>/run-<seed>/`, then writes `<out>/playtest-repeat.json` and `.md`: each step's passes,
  its frames' least, median and most, the seeds that failed with their failure, and its tightest wait. A
  timing-sensitive step is tried with `--only STEP --repeat 10` (about 12 to 25 s a run) before one green run is
  trusted. Every step's report also says which of its waits used the most of its budget (`tightest`: what, the
  frames used and allowed, recorded by `wait`, `press_until`, `settle` and `walk_to`), and `playtest.md` flags a
  passed step whose tightest wait used over half its frames.
- **The simulation beside the real game.** check.sh plays both routes against `test_playtest.py`'s simulation, whose
  numbers are the decomp's as read, or guesses. After a local run, `python3 tools/playtest/test_playtest.py --against
  out/x/run-*/playtest.json` (one report a seed: `--repeat` prints the command) plays the reports' route (their `--only`
  steps) in the simulation and prints, for each step, its simulated frames, the real ones' range and the ratio, and
  every note both have that differs (the memory's left out: the simulation doesn't model the heaps). A step outside half
  to twice the real frames, or a numeric note more than 10% off, is a WARNING line: a reason to look at the simulation,
  never a failure (it always exits 0, and it's no check: one real run is one seed's numbers, so none are recorded in the
  repo as targets). The start's menus are shorter in the simulation by design (nothing waits on them); the third boss's
  colossus's places beside his ring come from `z_boss_third.h` through `LAYOUT`, and what no header has (his knee's
  height over his foot, by his rig's pose; where his leap and dive land from his ring's middle, from Link's place) stays
  a warning.
- **The sweep** (`--route sweep`, CI's `play_test_sweep`, off by default and never a patch's verdict): after the
  route's start, every scene of the game's warped into from its entrance scene's first spawn (`route.sweep_scenes`:
  the decomp's entrance and scene tables, joined by file name, so nothing of the ROM is stored), at noon on day 1 and
  at 22:00 on day 3, each arrival sampled 60 frames with no text box closed and Link not waited for: a row each in
  `playtest.json`'s `memory.sweep` (its scene, entrance scene, clock, layer, room, lowest largest block and free
  total, object space, slots, actors, overlays, and the engine's lists at their fullest), the 20 tightest in
  `playtest.md`. A scene not reached fails its step by name (where the game went instead), and one that can't be
  played is a named skip of `SWEEP_NOT_PLAYED` (a table that only shrinks: empty today). Only the object space's floor
  holds there (a scene's own cutscene or crowd is the game's); a crash, a hang or a corrupt heap ends it as anywhere.
- **The engine's limits.** Every route reads the display lists' fill at each frame's end, the colliders, the soft
  sprites and the shared solid budget, and keeps their highs, failing past `mod_memory.py`'s `CEILINGS` ("Memory"
  below).
- **Traces.** `--trace STEP` keeps that step's camera, screen fill (`Play_FillScreen`'s registers, `gRegEditor`'s
  MREGs), main music, distortion and quake requests (`z_quake.c`'s globals, read by their symbols at the offsets its
  typedefs give, which `mm.py --check-layout` reads back from the decomp's file) and Link's cutscene action each game
  frame, keyed by the game's own frames since it began, run-length, in `playtest.json`'s `traces`;
  `tools/playtest/compare.py` compares two runs' (adding-things.md, "Moving something onto the kit").
- **The main music.** `mm.Game.main_music_id()` is the id `AudioSeq_GetActiveSeqId(SEQ_PLAYER_BGM_MAIN)` gives
  (`gActiveSeqs`: the sequence a command started, or the one it waits on fonts for), and `main_music()` adds the
  player's own sequence, whether it's enabled, its tempo, its enabled channels with an instrument or a wave and how many
  have their font loaded. The runner reads the id every frame, each change kept in order as the step's "music heard"
  note (the music it began with, the last step's, isn't one), and checks it at the step's end against `MUSIC_EXPECTED`
  (`route.py`, its part `route_parts/boss_continue.py`): a step's line is the `NA_BGM_` names it must hear in that
  order, `"!name"` for one it mustn't hear after the one before, a failure of kind `music`. A step's music is checked
  there, never in its own function; `Runner.expect_music(name, frames)` waits for one. South Clock Town at the start
  proves the reader on every route (its own music playing, its channels' fonts loaded). The lines: the prologue's
  Majora's Wrath then its own song, the first boss's town, his fight's theme out of the lower arena, the Giants' theme
  in the field (rising and walking), the second boss's over it, and the third boss's colossus's, then himself's, and
  never the Giants' again after his defeat. Two steps of the normal route play the arbiter's owners: "the statue's song"
  (`benPlaying` set as Link comes into the field at noon: it plays, and stays across 17:10, into the night and into the
  Final Hours with the time of day held at `TIMESEQ_REQUEST`; South Clock Town's own music out of the field, the field's
  own back in) and "the march's theme past 17:10" (the visit the Giants rise in, their theme on its cue, the clock run
  on across the evening's change). Clock Town's main sequence (`NA_BGM_CLOCK_TOWN_MAIN_SEQUENCE`) runs its day's on the
  player, so the player's own sequence isn't always the one started.
- **Another CPU.** `--cpu dynarec|cached|pure` sets the core's `R4300Emulator`: the recompiler (CI's, the default), or
  its cached or pure interpreter, which count cycles their own way, so a seed's frames can differ between them. A step
  that fails under the recompiler on every seed and passes under the pure interpreter points at the recompiler, not the
  game: only then is it a named skip (adding-things.md, "A step in the play test"). `emulator.cpu` records it, and
  the summary names it when it isn't the recompiler. The interpreters play the routes too, more slowly; the Check
  workflow runs the self-test under `--cpu pure`. There's no RSP switch: the high-level RSP is
  the only one of Ubuntu 24.04's that's tried (cxd4 isn't packaged, z64's low-level one is untried).
- **The game by name** (`mm.py`). Symbols come from the build's ELF (`decomp/build/n64-us/mm-n64-us.elf`): a global or
  an assembly label by its name (`mm.Elf.find`); a C static has none (IDO gives a static no symbol, and the build drops
  the debug info that would name it), so it's found through the relocations the link keeps (`mm.Elf.statics_of`,
  "Memory" below). Structures at the offsets of `LAYOUT`, which check.sh checks against IDO (above). The running game
  state is the system heap's (`malloc_arena`'s) block whose `main` is one of the game states' (a file select's relocated
  by its overlay's load address), so the file select's menus and play's fields are read wherever they were put; Link is
  the player category's first actor; a save flag is read by its registry name (`tools/mod_flags.py`). A **crash** is
  `sFaultInstance->faultedThread` becoming non-NULL: its PC and return address named from the ELF (a function of the
  code segment, or of an actor, game state, kaleido or effect overlay loaded then: `Func+0xOFF (actor overlay N)`), its
  cause in words and its bad address, and the game's own hang-up message (`Fault_AddHungupAndCrash`'s "HungUp
  file:line") when it was that. A **hang** is no frame for 30 seconds without a crash, or the game's frame count
  standing still. No frame while that count still goes up (read twice, a quarter second apart) is **no draw**: the game
  runs but hands the RSP no graphics task, as `Graph_ExecuteAndDraw` skips it when a display list has overflowed its
  buffer (`graph.c`, `THGA_IsCrash`), so a heavy scene isn't called a hang. **Memory**: the actors' heap
  (`sZeldaArena`, walked: free, its largest block, nodes), the system heap, the object space's free bytes and the
  actors' count, every 20 frames and at each place; the run's lowest of each. A corrupt heap, either of the two (a node
  without its magic, or more nodes than a heap can hold: a loop), fails the run; every walk of the game's RAM is
  bounded, and the watchdog ends a run whose frame callback has kept its lock 10 seconds (the harness stuck in it).
  (The US build counts no failed allocation, `__osMalloc.c`'s `CHECK_ALLOC_FAILURE` being empty for it, so the largest
  free block is what warns of one coming.)
- **The routes** (`route.py`) are steps, each a generator that waits on the game's state with a budget of frames, never
  on frame counts or wall time, and fails saying what it waited for and what it saw instead (the file select's menu and
  keyboard, the scene, room, Link's place, the text box, the transition). The **normal** route: the title (Start), a new
  file (A on file 1, a letter, Start to End, A, A on the file, Yes: each press waiting on the file select's own modes),
  the prologue played through (its text box closed) to South Clock Town at dawn, Tatl's lines
  (`WEEKEVENTREG_MOD_STORY_TATL_SEEN`), a walk ahead and back (the stick steered as Player reads it: the camera's input
  yaw plus the stick's `atan2(-x, y)`), then warps (the game's own transition: `nextEntrance`, a fade,
  `TRANS_TRIGGER_START`) through North, East and West Clock Town, the Laundry Pool and Termina Field, each settled (text
  boxes closed with B; the scene's title card, a message mode of its own that ends by itself while Link can act, waited
  out with nothing pressed) and measured: Link never free in a place (held, or a cutscene that doesn't end, which no
  watchdog sees: the game still draws), or not free before a warp, fails its step, the place measured all the same. Then
  the mod's cutscenes that aren't a boss's, each on the boss kit's director (`SHARD`, `FRUIT`): the companion's item
  used on flat ground in Termina Field and again by a step in South Clock Town (a spot found on the scene's collision as
  the game keeps it in RAM, `Game.collision`, never coordinates of the ROM's), the Salesman's dance in the burned town's
  Clock Tower (the town's light waited on first at its module's weather's targets, `Game.env_adj`, and back at the
  scene's own once the dance has cooled it), the fire power's chest it brings and the fruit eaten. Each is watched every
  game frame (`cutscene_watched`): Link in its actor's hold (`Game.link_hold`, `ModHold_Kind`'s answer read from
  `gModHold`, the hold's state named in `mod_hold.h` for `LAYOUT`), its camera the kit's sub-camera until he's let go,
  the eye over the floor under it (the kit keeps it 30 over), the director's clock still under the box it waits for
  (then closed with B), a time stop never started (D-Left pressed now and then), what it gives in hand by the frame he's
  let go, then the game's camera back; each shot's eye over its floor is noted (a lifted shot shows as a number), and
  the screen's fill traced each frame (`fill: <label>`, what a move of its flashes onto the kit is compared with:
  `compare.py`). With the memory route's boss steps, two of a boss's cutscenes met with Link where a hold can't begin:
  `EPONA`, Link brought into the third boss's fight on Epona as the game brings in a rider (`gHorseIsMounted` with her
  song, `Game.mount_on_entry`: no horse placed by hand), no intro while he rides on his ground, then at the colossus's
  third fall back on her with A: his phase's gate asks her to let him off (`ENHORSE_FLAG_6`, `Game.dismount_asked`), and
  the hold begins only once he's off, the request taken back; and `SWIMMER`, the first boss's camp on Great Bay Coast,
  Link swimming in from the nearest sea a straight walk leads up from (the scene's water boxes and collision,
  `Game.water_boxes`): never held while he swims, held on the sand. The **trial** route: the same start, then the
  trial's door (its place line's framed `ACTOR_EN_DOOR`, found among the actors by its params and its exit in its
  rotation) walked up to square on until the game offers it, then A: the offer is the game's own (`Game.door_offered`:
  Player's `doorType` and `doorActor`, which `EnDoor_Idle` sets while Link is within 20 across, 20 up or down and 50
  ahead of it, facing it, `z_en_door.c:481-551`), never a distance of the route's, since the framed door's solid frame
  holds him off 44 out square on (a target nearer than that is out of his reach while the door is his to open). Then the
  Trial Dungeon (its scene id and entrance from the checkout's `src/mod_scenes.def`), north through the loading hall
  past its far loading plane until the room is 1 (`En_Holl` loads the room ahead within 150 of its middle, makes the
  room behind the current one again past its middle, and finishes the change only 150 beyond it: `EnHoll_VisibleIdle`,
  `z_en_holl.c:146-217`), onto the floor switch (switch flag 0x01) and the event's chest (`ACTOR_EN_BOX`), through the
  shutter into the fight room and its enemy fought with the sword (its red flash, its death, its drop, its flag:
  [Enemies](#enemies-the-kits-general-names-for-fighting)), then warps into the Trial Hall and the Trial Field, where
  its imported models are found (the statue's object of the mod's own loaded in the object space, read by its slot's id,
  and the crate's and the statue's actors there, their ids from the trial's patch and `src/mod_objects.def`), and its
  skeletons animate (the puppet's and the flower's `SkelAnime`, right after their actors' `Actor`: their limbs as many
  as their headers number, their frame moving on within their animation, their second animation played once and their
  first again; then what the game played: each joint table, read once its blend is over, equal entry for entry to its
  animation's frame as `tools/animread.py` reads the C the kit wrote, the one `tools/test_anim.py` checks; Link put 90
  degrees round from each, its head turning toward him before its body, then its body facing him and its head back to
  the front; a time stop holding their frame, joints, head and facing; and both, and the imported models, there again
  after the field's left for the Trial Dungeon and come back to). Around the floor switch, the trial's sounds (6.8):
  before it the mod's own soundfont found loaded in the audio heap's permanent pool, and after it the event's chime
  (`NA_SE_MOD_TRIAL_CHIME`, a voice on that font) heard as the chest appears, looked for every frame: its bank's entry
  in `gSfxBanks` playing, sequence 0's layer for it among the mod's own channels (after `CHAN_MOD_SFX_SILENT`, before
  `SEQ_0_END`, read from the build's `seq_0.prg.o`), its instrument inside the font's place in the pool. Every look at
  the memory reads the audio heap too: the misc pool's room past the sample DMA buffers, the permanent pool's, the DMA
  buffers it got, and the temporary sample cache (the run fails if it didn't fit). Both routes end with the **memory
  route**: the heaviest scenes and the mod's heaviest moments, each measured (see [Memory](#memory)); the normal route
  then plays the save (below). A walk that's for something the game decides ends on the game's own condition
  (`walk_to(..., until=...)`). A step that fails is reported and the route goes on where it can (into the dungeon by a
  warp if the door didn't open), so one run says as much as it can; the boot, title, new file and South Clock Town steps
  end it.
- **The save, played** (the normal route's `saves:` steps; [The
  save](#the-save-the-flag-registry-and-the-mods-save-area)), each row read from `tools/mod_flags.py` and the boss kit's
  `sBossSaves` (`mm.lifetime_cells`, `boss_save_lines`), never a list of the route's, the save area at `LAYOUT`'s
  `ModSave` offsets. **The Song of Time**, played in North Clock Town (Tatl's lines in South Clock Town would set her
  row as the song ends): one bit of every row set, the place flags, the boss lines' cycle and forever bytes and a cycle
  line's stage, a quest's nibble and the heli keys on a C button, then each checked by its lifetime (a `keep` row and
  the kept place flags still set, a `cycle` row and the cycle's place flags clear, `retired` left alone, every boss
  line's stage and cycle bits cleared and its forever bits kept, a cycle quest's step cleared and a kept one's kept, the
  C button's item and slot still there). Before it, **a first cycle's moon crash** (the route's file has played no Song
  of Time): the game's count of cycles ended (`threeDayResetCount`) written into RAM as 1, the clock put at 5:58 on the
  third day, waited on through the fall: South Clock Town on the first day, never the Clock Tower's inside on the way,
  and the count 0 again (the file read back from the flash decides, not the RAM's). **The moon crash**, after the song:
  every row's bits set in RAM, the save area trampled, the clock put at 5:58 on the third day, waited on to the fourth
  day and through its fall until Link is in play again: South Clock Town on the first day as the story starts, never the
  Clock Tower's inside on the way (the user's decision: every cycle's crash on a story file comes back so), every row
  the last save's (`Sram_ResetSaveFromMoonCrash` reloads the file) but `keep+crash`'s, the RAM's from before the fall,
  and the save area the saved one. **An owl save of an old file**: the file written in RAM as a version-0 save keeps it
  (the Longshot's id on C-Left at the truck's slot, the Hylian Loach in a bottle, telekinesis on its retired bit 99_80),
  Clock Town's statue activated, the owl's question answered Yes (the game quits to the title), and the file loaded back
  through the file select: by the statue in South Clock Town, the truck's own id on C-Left at its slot, the heli keys in
  the pouch and the bottle empty, telekinesis on its new flag and 99_80 clear, each retired row that moved to a place
  flag clear and its place flag set, the version `MOD_SAVE_VERSION`, every other row and the rest of the save area as
  they were, and the first boss's session stage (set in the file select) reset by the file's load. **An owl save of a
  version-1 file**: version 2's step alone, with telekinesis's level and no pouch flag (nor its old one) and the retired
  rows that moved to place flags set: telekinesis in the pouch, each old bit moved to its place flag, everything else as
  saved. **An owl save of a vanilla file** (no mod row, a save area of zeros, no mod item on a C button) lands by the
  statue too, never in Majora's Lair, the version `MOD_SAVE_VERSION` and the Developer Kit given, nothing else of the
  mod's set. **The fire power's town through an owl save**: the town burned (the first boss's stage at the bay), cooled
  and its chest not opened (his own session flags) written before the save, and once the file's loaded back his stage 0,
  the town's flags gone with it and no chest outside the Clock Tower; then the town burned and cooled again in the same
  cycle: the chest there (its opened flag went with the reload too), opened, and gone. A vanilla file's first load (the
  file select's new-cycle way in) isn't played: only the owl save's. The simulation plays the seven, and fails each on
  its own break: a `keep` row the song drops, a `cycle` row it keeps, a crash that forgets `keep+crash`, a first cycle's
  crash landing with the Salesman or a later one's not the story's way, a borrowed id left after the load, version 2's
  step not run on a version-1 file, the fire power's town's flags outliving the reload that starts the town again.
- **The trial's person** (6.3), after the Trial Hall: found by its profile in the actor table (the ELF's
  `En_Trial_Person_Profile`: the line of `gActorOverlayTable` that points at it), walked up to and talked to with A
  (its first box's id from the trial's header); its question answered with its second choice (the cursor moved down
  a step, as `Message_HandleChoiceSelection` reads the stick, and read back from `msgCtx.choiceIndex`); its gift held up
  and its place flag set (`MOD_PLACE_FLAG_EN_TRIAL_PERSON_GIVEN`, by its registry row), the wallet noted; asked again,
  its answer for a gift given; then an item shown at the game's item prompt (C-left: the test masks' Romani's Mask)
  and its answer for one. See [Conversations and people](#conversations-and-people).
- **The trial's shopkeeper** (6.4), after the person: the Trial Hall entered again at 9:00 (the clock written once the
  warp is under way, so the scene starts at that hour and no day goes by), the shopkeeper found by its profile and seen
  drawn, Link walked to the front of its counter and A pressed for its welcome; a red potion bought (its box reached
  with "Something else", "I'll buy it" chosen: rupees down by 20, the accumulator counted, and a bottle holding one;
  its get-item text, 0x5B, is two boxes, the first ending in a box break that waits at `MSGMODE_TEXT_AWAIT_NEXT` for
  A, B or C-up and never reaches `MSGMODE_TEXT_DONE` without it, so reading on presses A at a box break too),
  the arrows refused (the debug save's quiver is full: its "can't carry" box), the mod's flyer keys bought (their
  pouch flag, by its registry row: one of the mod's items, held up by the give kit: Link held by the shopkeeper,
  raising them, the flag set while he's held, then let go and its thanks); then the clock moved as the Song of Double
  Time moves it, 15:00 (on its walk where the schedule kit puts it: its walk's points read from its source,
  `mm.schedule_point`), 20:00 (at its evening spot), 1:00 (not drawn: `Actor.draw`), and the hall entered at 9:00 again,
  the shopkeeper back at its counter. See [People's hours, paths and shops](#peoples-hours-paths-and-shops).
- **The trial's song** (6.9), the trial route's step after the Trial Field: its teacher (found by the slot its line in
  the trial's patch gives it, `mm.mod_actor`) walked up to and talked to, its text closed and the song's learned flag
  set; the ocarina out (C-Right, until `MSGMODE_OCARINA_PLAYING`), the song's notes pressed one by one as its line in
  `src/mod_songs.def` has them, and its warp waited for (the scene its entrance names), then measured there.
- **Sounds left on.** At each look at the heaps the harness reads every sound effect bank's playing entries
  (`gSfxBanks`), and follows each one every frame after: a sound whose sequence 0 layer loops forever
  (`tools/check_sfx.py`'s `looping_sfx`, from the decomp's sequence 0), played without `- SFX_FLAG` (its id keeps
  `SFX_FLAG_MASK`'s bits) and playing unbroken in one entry for `STUCK_SOUND_FRAMES` (600 frames, about 30 s) without
  a scene change, was left on: it fails its step as a **sound** failure, named and with its position
  (`gSfxDefaultPos` or an address), unless `STUCK_SOUND_EXCEPTIONS` names it (the game's own meant to, none yet). A
  sound that ends can only be played again (a flyer's rotor every few frames), so it's never one.
  `check_kit_calls.py` keeps the same in the
  source: a looping sound named without `- SFX_FLAG` in a call with no actor's position and no `AudioSfx_StopById` of
  it in its file is one of its `ALLOWED` sites (today's, which the run saw none of left on), so a new one fails.
- **The camera, every game frame.** While play runs, the harness reads the active camera once a game frame (the game's
  own frame count: the emulator's frames come faster): which camera it is, its eye, the point it looks at and its tilt
  (`Camera.roll`, which the view's up is turned by). A jump is a different camera, the eye or the point moved more than
  60 units in a frame, or the horizon turned more than 0x1000; a jump straight back the frame after is a flicker, and 4
  in a row fail the step as a **camera** failure, with both places and tilts in numbers (a cut is one jump, and stays):
  a horizon a quarter turn over every other frame is one (a roll's step overflowing in `Math_ScaledStepToS`). The memory
  route plays one of those cutscenes for it: **the first boss rising out of the lower arena** (his story at
  `MOD_TRUCK_FIRST_ROUND_THREE`, after its memory moment there), Link put down inside his ring as the game's respawn
  puts him down (`world.pos`, `prevPos` and `home.pos`: Player's next wall check starts from `home.pos`), the rise
  watched (its tilt, its level, its kick) and its text closed, then his fight: Link not held at the ring's wall more
  than 20 of its first 60 frames (a **ring** failure, with his distances and the health he lost), and inside it as it
  begins (his distance from its middle, read from the first boss's `ModBossArena`; a check that can't fire while
  `BossFirst_StartLowerFight` brings Link inside before the fight begins, kept for when that changes). Its fight's start
  is then measured as a moment of the memory route, with The World's timer raised so the first boss stands frozen and
  the route goes on with Link unhurt. The step doesn't play the drag to the lower arena (it comes only out of phase
  two's crash, which no route reaches: the step puts Link down itself, and the rise starts as after a game over, never
  moving him), so it catches a pin at the ring's wall once the fight is on, not a drag. A move of Link must leave
  `home.pos` where it put him (Player's next frame makes it `prevPos` and tests every wall from it); the host test
  `test_playtest.py`'s `test_move_player` compiles `ModBoss_MovePlayer` from its own text and plays a long move across a
  wall against Player's frame as `z_player.c` has it (`prevPos` from `home.pos` first, `home.pos` from `world.pos`
  last), and fails the old code (left at the wall). The simulation (`test_playtest.py`) plays the rise with the old
  code's faults too (`MemorySim(roll_flicker=True)`, `drag_outside=True`, the latter a state it fakes: the real route
  can't reach it), and the route must fail each by its kind; the camera's is the real old code's (the rise levels the
  horizon with `ModBossCam_Roll(0, 0)`, which flickered).
- **The pickpocketing's meter** is on the normal route ("the pickpocketing", `route.py`'s `step_pickpocket`): into
  the Clock Tower at its door's spawn (spawn 1: the scene's cutscene list starts one at spawns 0, 2, 4 and 6, and 4's
  walks Link out into South Clock Town; the Salesman stands idle there, EnOsn_Init's cutscenes being entrances 2, 3
  and 6), round to his left side and behind him, read from where he stands and faces, until the A button's label is
  the grab's (`DO_ACTION_GRAB`: the mod's own test), then A, and A again in the hand's reach: a fumble, caught, his
  text closed and the steal gone; again, and A on the first frame the marker (`EnTruck.meter.pos`, through `LAYOUT`)
  is in the gold by the meter's own test (`mm.meter_in_gold`): the keys got (their pouch flag), the flag put back
  after. The simulation plays the steal on the
  meter's C compiled on the host, and A seen 8 frames late misses the gold and fails the step. The timeout's and the
  miss's branches stay the host test's. Its reckoning is a file of its own with nothing of the game's in it
  but `Math_SinS` (`ovl_En_Truck/z_en_truck_meter.inc.c`), which the steal runs and draws, and `test_playtest.py`
  compiles it on the host and plays it frame by frame: any A in the reach after the grab's is a fumble, a mash from
  the grab at any pace never wins, the meter's first frame drawn is its start at the left end, the gold first comes 8
  frames or more after it's up, each crossing is 3 frames or more, a single press wins exactly when the marker drawn
  then or on the two frames before was in the gold (the picture's lag), and the marker is judged by its middle pixel
  against the gold's pixels, as both are drawn.
- **The trial's minigame** (6.10): after the Trial Field, the runner's minigame and quest are played, a time stop raised
  by the companion's own timer while the HUD's timer counts, and the save's quest step and best score read back
  ([Timers, minigames and the quest log](#timers-minigames-and-the-quest-log)).
- **Colossus mode** (the third boss's head), the trial route's step after the minigame, in the Trial Field: the head
  given (its pouch flag by its registry name) and put on C-Left, its press in the field's open middle, the colossus
  among the props (`ACTOR_EN_COLOSSUS`), Link hidden (`Player.stateFlags2`'s `PLAYER_STATE2_20000000`) and carried (his
  parent the colossus), the colossus at its height (`EnColossus.grow`), the stick walking it, then walked round the
  pond's north side to one of the trial's enemies in the field's far corner (`tools/trial/mod_trial_field.py`) for a
  stomp that must strike it (a red flash, or dead at once), and the head's C button again: the colossus gone and Link on
  the ground, free, not hidden, inside the field. The memory route measures **Link as the colossus in Termina Field**
  (out from the gate into the field, then C-Left), and **the head refused beside the third boss's colossus** in a later
  cycle's march (the head's kept through the Song of Time, and the third boss back at the front of the march): pressed
  three times, the colossus must never rise there, never his look twice over on top of the Giants.
- **The Giant's Mask**: in the trial route, refused in the Trial Dungeon, its roof 240 over its floor (three presses:
  never put on, grown or held in the change; the error sound noted: the headroom's refusal, never its several rooms'),
  and in the Trial Field put on (never held in its change, `PLAYER_STATE1_100`, nor taken off as it ends: the shrink's
  sound), walked (his run never the giant boots' 3.5 a frame, his body, C-Down greyed, the drain), taken off, run out of
  magic, a time stop twice and once while he's giant (the companion's magic never stuck, and still giant after it), and
  a warp while he's giant leaving him himself with the meter idle (`mm.Game.giant`, `set_magic`). The memory route
  measures **the giant in the third boss's fight** (his colossus's look, the Giants and the body, the giant held through
  it): the mask not greyed; the colossus stands beside the ring, out of reach, so the giant strikes the ankle of his
  stomp, planted in the ring (his opening, `BossThird.opening`), waited for in the ring's middle, or farther from the
  colossus when the playable area holds him nearer it than his own range (his steering's `nearDist` and `farDist`, read
  from RAM: only his sweeps and slams fit there), and one blow must raise his topple 4 (the giant's x2 on the opening's;
  2 outside one); still giant through his falls and the roars he rises with; and out of his colossus, the rule's change
  taking the mask off at once and himself refusing it. The normal route's **sky, ceiling and falls** step
  (`GIANT_ROOF`): pressed three times in the Milk Bar (one room, no sky) and in the Fisherman's Hut (one room, a sky,
  its roof over the spawn within the reach: `tools/kit.py giant-fits` picks both), each refused at its press with the
  error sound and no magic spent, the scene's sky read at run time beside it (`mm.Game.giant_place`: the ceiling's case
  needs a sky, or it's a harness failure); then in Termina Field, giant, put 1000 over his ground (where Player measures
  a fall from written with him, as a ledge that high leaves it) and unhurt, and 5000 over it and hurt (EnKyojin_Fall's
  measure at a man's proportions, and the fall rule still there); his body's height (`ModBoss_PlayerBody`'s,
  `giant_body`) noted against `MOD_GIANT_REACH`, a failure only if it's taller. The normal route's **giant and colossus
  through a scene of several rooms** (`ROOMS_BODIES`, after the abilities anywhere): Ikana Graveyard by day, its loading
  hall found at run time (`mm.Game.room_ways`, the scene's transition list in RAM), and every frame while Link crosses
  it, once he's further from its plane than any hall acts, the room on his side must be in memory
  (`mm.Game.rooms_loaded`: the room context's current and last rooms), and each crossing must finish the change (his
  side's room current, the other let go). The giant on its near side (his ledges a man's, `mm.Game.ledge_reach`), walked
  across, the mask off; then Link back, put close to the hall facing away from it and the head pressed: the colossus
  rises where the pass opens out, Link borne across behind it, then it's driven away, Link back across, his seat never
  over `MODVEHICLE_ROOMS_SEAT`; turned to the hall, Z and A: its leap never across it; the head again, and Link on his
  feet with his side's room the scene's.
- **The march's march and its views** (the trial route's last steps, "the Giants' march by the clock", "the Giants
  through the Astral Observatory's telescope" and "the Giants seen from South Clock Town"): the march written as begun
  at 6:00 on the first day and risen (the registry's rows: `set_march`, its start a `field` row, `mm.Game.set_field`),
  the clock half the march later (`MOD_MARCH_DURATION` of LAYOUT), Termina Field: the field's director's ring
  (`EnMarch.radius`) must be the one the clock gives (`mm.march_radius`, the game's sum: the 13 hours, the radii),
  halfway in. Then the field through the telescope (its spawn, `ENTRANCE(TERMINA_FIELD, 10)`: `mm.Game.telescope`,
  `ACTORCTX_FLAG_TELESCOPE_ON`, must say Link looks through it): the view must come (never the field's Giants), draw
  some of them and ring them at the clock's radius round the Clock Tower; then out of it. Then South Clock Town at the
  same time: its view (`EN_MARCH_TYPE_VIEW`, its place line's) must come, draw some of the Giants (`EnMarch.drawn`),
  ring them at the clock's radius round the town's middle there (the scene's moon's place, `mm.Game.moon`, which mirrors
  `EnMarch_FindCentre`'s types, or its line's pos with no moon: which, the moon's `En_Fall` type, the ring's middle and
  the scene's far plane are noted); then the march's stopped (`MOD_PLACE_FLAG_MARCH_STOPPED` written) and they must fall
  (`EnMarch.falling`) and be gone. Both views' rings must also stand round the Clock Tower's own actors (`Obj_Tokeidai`,
  the nearest within `TOWER_REACH`, 500): found apart from the moon (or line) the view reads, so a scene whose moon
  isn't over the tower fails. A ring off the clock fails as `march` (the field's) or `view`, a view off the town's
  middle or the tower, or none through the telescope, as `view` (`test_playtest.py` runs them against a simulation of a
  day's march, a view ringed round elsewhere, a telescope with no view, as the old code had it, and a tower that isn't
  where the town's middle was read).
- **The sword master's quest** (the normal route's steps after the Fierce Deity in town, `route_parts/swordmaster.py`;
  [A game person's talk](#a-game-persons-talk)): the Swordsman's School warped into at noon on the first day (the clock,
  form, mask, quest step and flags written as the warp is under way, each put back by the last step), his remake found
  in the game's master's place, never the game's own. His offer read through: his own greeting by the day, by name, the
  tale, Yes, Tatl's line on the bird the box straight after it, the journal held up (its pouch flag), the quest at its
  first step and his place flag; asked again, his second greeting and the reminder. The screen: Link walked straight at
  him, held at the game's fence (`EN_SWORDMASTER_FENCE_Z`), never through it. The Bunny Hood (given and on C-Left:
  Player takes off a mask on no C button), Deku, Goron and Zora Link and the Fierce Deity: each his line by name for
  that mask or form on the day, and no more. Takkuri's drop: in Termina Field with the quest begun, Takkuri waited for
  and beaten as a blow that beats him leaves him (his health 0, written), the place watcher latching him waited for
  (`mm.Game.drop_watch`, `gModPlaceDrop`), put down in front of Link and gone, the watcher spawning what he drops, the
  pickup where he fell, walked into and held up, the quest at its second step; with the charm Link's already, the
  watcher stays without him and nothing drops. Then the relic shown at his item prompt (the quest's third step, his
  place flag), worn before him, and the last night (the game's sign in his place from 23:00, him in the back room). The
  trial route's "a drop from a game enemy": a Keese of the trial dungeon's fight room, under the trial quest's step and
  with the journal taken off Link, drops it where it fell (its latch and its spawn waited for as Takkuri's are), held up
  (both put back); "the trial's remake" opens on the bean seller's own line by name (`TRIAL_MS_NO`,
  `mm.TRIAL_GAME_TEXT`) before the remake's greeting; "solid pieces" walks Link into the gallery's screen, stopped its
  standoff away (`EN_SWORDMASTER_SCREEN_STANDOFF`, from the headers). The memory route measures the school with him and
  his screen, and Termina Field with the charm where Takkuri fell, both on the first day before the first boss's story
  and the march (put back after: the Giants' moments before leave the town burned, its people gone with him, and the
  march on, when Takkuri isn't in the field). Phase 3's, in both routes (each step's own writes put back in a
  `finally`): the Gilded Sword stomped flat on his rest (`BLADE_REST_SCHOOL` in the normal route, `SWORDMASTER_CALL` in
  the trial's), his call waited for with no button pressed (his first box up within his settle, the call's give-up and a
  slack, Link talking to him) and read through box by box, exactly (`talk_on`: a box of another text, or the same text
  begun again after its box was done, each once; a box break of one message never counts), the quests and his record
  after; the trial's `SWORDMASTER_UNSEEN`, the Gilded Sword stomped flat on his last night (no remake to take the note:
  it stays untaken, his record as it was, and gone by the next visit), then stomped again before him on the first day,
  flat already, his call the gold leaf's verdict and his record made (the simulation's `already_unseen` fails it);
  `SWORDMASTER_VERDICTS`, the blade note written in front of him (`mm.Game.set_blade_note`, as a stomp leaves it) for
  each verdict, box by box, none for an awakened blade nor before his quest's step 3 (the note taken all the same);
  `SWORDMASTER_FLAT_TALK`, the great blades' talk with a blade of Link's flat and with none (`MODCOND_BLADE_FLAT`), and
  Tatl on the Gilded Sword once it's the one he hasn't seen; `SWORDMASTER_HINT`, Z held on him and C-up, Tatl's hint by
  its id (the great blades' while they wait, then who he is); and the trial's `SWORDMASTER_RECORD_SONG`, his record and
  both quests kept through the Song of Time and his cycle's flag cleared.
- **The kit's proof steps.** In the memory route, his flyer's fight beaten (`FIRST_DRAG`: Link put at his spot, the
  intro, then the developer kit's boss blows and one hit kills to its crash), and the lower arena's drag that once left
  Link outside the ring: his story at `ROUND_THREE`, the same the first boss's fight out of the lower arena begun with
  Link inside its ring and not at its wall (the simulation's `drag_outside` fails it as a ring failure, as it does
  `LOWER_RISE`), the flyer's health at 0 by the crash and the tools off in the lower arena's fight after (`blows_off`).
  After the first boss's rise out of the lower arena: each of his attacks played twice (`FIRST_GUARD`: his deck's every
  card, dealt by writing his bag to hold it alone, and his claws, by putting Link in their reach), once with Link's
  shield up facing him, where the guard must be up some frames of it and take a blow (his annoyance rising,
  `ModBoss_TakeBlocked`, on a frame the guard was up and Link off the ring's wall, whose shove annoys him too) and
  nothing may get through it, but his bolts, which must land through it (`MODBOSS_HIT_UNBLOCKABLE`), and the blasts that
  go off on the ground round Link (`FIRST_GROUND_BLASTS`: his barrage's and his death ball's, which strike from where
  they went off: noted, not failed); and once with it down, where it must land. Then his defeat (`FIRST_DEFEAT`): the
  fight watched first with the developer kit's boss blows off (`blows_off`: Link free, his health unchanged, none handed
  over), then the blows and one hit kills, a line a blow, to his finale, the tools kept on through it (none handed over
  with Link held), the nuke, his statue, and his keys held up by the give kit and in the pouch by their box; then the
  first boss out of the lower arena again, his fight begun, so the statue's set-up after leaves the field with him in it
  as before (the old march's leak beside him). After the second boss's fight let run, his defeat (`SECOND_DEFEAT`) on
  the same tools, the same watch with them off first: his health to his phase line, his bandana tied on in its cutscene
  (the tools on and no blow landing in it), then to 0, his defeat's cutscene, the katana left planted where he knelt and
  taken once Link's put on it. In the normal route, the march's awakening (`AWAKENING`: inside the moon, every one of
  its children filled with the gathering, Link at the puddle, its director's hold until Termina Field with the march
  begun), the truck's and the flyer's driving hints (`DRIVING_HINTS`: each asked of the HUD's stack every frame at the
  wheel, its block faded and none asked once Link's out), and the flyer's guns (`FLYER_GUN`; "the flyer and its keys",
  its guns). The truck held at the first boss's ring wall has no step: every meeting of his puts Link out of the vehicle
  (`ModBoss_FreePlayer(MOD_BOSS_FREE_VEHICLE)`) and the vehicles are refused in every fight, so no fight of today's
  reaches the arena kit's hold of what carries Link.
- **What comes out**: `playtest.json` (each step's result, frames and what it saw; each place's scene, room, Link's
  place and memory; the lowest memory; a timeline of the game's state changes; the emulator's speed) and
  `playtest.md` (the same as tables, the CI run's summary), numbers only. With `--render` the run uses a real video
  plugin (Rice's, under `xvfb-run` with Mesa's software OpenGL) and reads the screen back: its brightness at each
  place, and a failure for a screen that stays black while Link is free; with `--frames` the pictures too (the CI
  build's opt-in `play_test_frames`: they're made from the user's ROM). The picture read back is **one frame behind**
  the game's state read that frame: over a warp's fade to black (the transition's fade, `mm.Game.fade`), the screen
  first reads black the frame after the fade is whole (`dark_after` 1 on every warp of every run that measured it),
  and the brightness on the way down is best explained by the fade's strength a frame before (`lag` 1, but 0 on the
  normal route's first warp, where the fit can't tell them apart): `Runner.watch_screen_lag`, the report's
  `screen_lag`. So a look at "that moment" reads the frame after it. A rendered run plays as the headless one does,
  at about half its speed, so CI's build can run it as a second, warning-only pass (`play_test_render`,
  docs/github-build.md, "The play test").
- **Proved without a ROM.** `scripts/playtest.sh --selftest` runs the harness on a test program of the mod's own
  (`tools/playtest/selftest/boot.s`, no Nintendo code, run as a ROM's boot code): every button and the stick read back
  through the PIF exactly, RAM read by the ELF's symbols, a NULL read's crash seen and named (`Selftest_Crash+0x0`,
  through a stand-in fault manager laid out as the game's), a hang seen, and the program running on without handing
  the RSP a task (Z and Start: as the game does on a display list overflow) told apart from it; with `--render`, the
  screen read back (black: the program draws nothing; the buffer is filled with a pattern first, so a read that writes
  nothing is no picture, never a black one). The Check workflow runs it on every push.
- **What it can't do:** judge how a frame looks, hear the sound (it measures it: a level and a tone's energy, never
  whether it sounds right, nor a sound picked out of the music by ear), play on real hardware's timing, or run without the
  user's ROM (CI's `ROM_URL`, or a local build). A crash only the emulator has (its high-level RSP) would fail CI for
  nothing: such a known issue is a named skip in the route, never a silent one (`Step(..., skip="why")`: not run,
  not a failure, listed as skipped with its reason in the report and the verdict), and only once it's been told apart
  from the game's by its seeds and `--cpu pure` ("Another CPU" above; adding-things.md, "A step in the play test").

## Memory

How much RAM the game has, what the mod takes of it, how that's measured and the budgets set from it. **Every number
is in one place, `tools/mod_memory.py`** (`python3 tools/mod_memory.py` prints them): the vanilla game's, from the
decomp's tables (`VANILLA`, `OBJECT_SPACES`, which `mod_memory.py --check` reads again in check.sh), the mod's static
cost (`STATIC`), the measurement (`MEASURED`), the margin (`MARGIN`), `AMPLE`, the code budget (`code_budget()`), the
system heap's floor (`system_heap_floor()`) and the play test's floors and ceilings (`FLOORS`, `TRIAL_FLOORS`,
`CEILINGS`). This section names them and prints none of them: a figure copied here would be stale at the next
measurement. `MEASURED` changes only through `tools/mod_memory.py --measured`, never by hand; reading a CI run's
measurement in is docs/github-build.md, "Memory".

**The rules.**

- **Memory decides where code lives.** Every byte of the code segment (its `.bss` too), each file the ROM gains (its
  dmadata line: the code segment comes after it) and every byte Player's overlay grows come off the actors' heap in
  every scene, whatever is loaded; an actor overlay only while one of its actors lives. The largest free block of the
  actors' heap is the number, not the free total: an overlay is loaded whole, into one block.
- **Overlays can't call functions in other overlays.** State that features share goes in the code segment
  (`src/code/z_mod_*.c`, listed in `spec/mod_code.inc`); a helper actors share goes where the next rule says.
- **The overlay-kit rule.** While `mod_memory.overlay_kits()` is true (the measured headroom above `MARGIN` is under
  `AMPLE`), a new kit an actor uses (talking, schedules, shops, an enemy's death, animation helpers, minigames, a helper
  for a boss) is an **overlay kit**: static functions in `src/kit/*.inc.c`, included by each actor that uses it, after
  its header, so its bytes are in that overlay's budget and in RAM only while that actor lives. Only registries and
  dispatcher rows go in the code segment, each raise of its budget on purpose. Two overlays never define one symbol
  (every overlay is linked into the one ELF: check.sh fails when two of the mod's files define one, which its own
  compiles, one file at a time, would never see). If a later measurement reads `AMPLE` or more above the margin,
  `overlay_kits()` turns false by itself, and a new kit several actors use may live in the code segment again
  (`src/code/z_mod_*.c`, `spec/mod_code.inc`), its bytes counted against the budget. The code-segment kits made while
  a measurement had the rule relaxed stay as they are, but for the pieces no actor of the normal build called, which
  are overlay kits now (the room kit `src/kit/mod_boss_room.inc.c`, `mod_boss_arena.inc.c`, `mod_boss_grab.inc.c`,
  `mod_boss_body.inc.c`, `mod_boss_fx.inc.c`), and for the kit code no overlay loaded at the measured tightest moment
  called, moved out when the room ran short (the third boss's line, body of parts and death: `mod_boss_grapple.inc.c`,
  `mod_boss_parts.inc.c`, `mod_boss_death.inc.c`; the first boss's orbs and blasts: `mod_boss_orbs.inc.c`,
  `mod_boss_blasts.inc.c`; the shots, beam and bolts, which the first boss, Link's flyer through the Link shots kit and
  the story's `En_Story` call: `mod_boss_shots.inc.c`, `mod_boss_beam.inc.c`, `mod_boss_bolts.inc.c`); what nothing in
  the normal build reaches is `tools/check_memory.py --unused`'s report (below). Code only the pause menu runs (the
  pouch's slot and the blade slot: `src/kit/mod_pause_slots.inc.c`) is the pause menu's overlay kit, included by the
  patch in `z_kaleido_item.c` and `z_kaleido_scope_NES.c`, its state still the registries' (`gModPause`): the kaleido
  area is as large as the larger of the pause menu's overlay and Player's, which take turns in it, so code there is free
  while the pause menu's stays the smaller (`tools/mod_memory.py --check` fails it otherwise, from the build's map).
  Link's movement requests and contacts (`z_mod_link_move.c`) are in the code segment because Player's update and the
  game's collision pass call them; the dash's checks, which only the actors that dash him make, are an overlay kit
  (`src/kit/mod_link_dash.inc.c`) and only the carrying is the code segment's.
- **Making room.** If there's no room, what the code segment holds that isn't needed every frame in every scene moves
  out, each move its own commit with an object comparison of everything else (the code segment's objects and each
  overlay's size, check_sizes.py's table, before and after): data one actor draws into its overlay or a data file
  (`src/static/`); kit code into an overlay kit when no overlay loaded at the measured tightest moment (`MEASURED`'s
  `at`, its scenario's overlays) calls it, whatever kind of actor its callers are (a boss, a vehicle of Link's, the
  story's actor) and however many, so its bytes come back at that moment and are paid only beside its callers, whose
  own moments have the room (an overlay pays only for the kit's functions it calls). Kit code an overlay loaded at
  that moment calls stays: moving it costs that moment as much as it saves. Neither moves what keeps state between
  actors, nor what the game's code, a module or a registry calls.
- **Big models are streamed.** A big model an actor draws only for part of its story (a boss's look by phase) is an
  object of the mod's own streamed in only while it's drawn (the look kit's `ModLook`, `src/mod_look.h`, the overlay kit
  `src/kit/mod_look.inc.c`; `ModObjStream` itself for one plain buffer), not overlay data held for the actor's whole
  life; an object of the game's kept for the scene through room changes is `ModObject_RequestEx(...,
  MODOBJECT_PERSIST)`, never `Object_SpawnPersistent` at run time; what's left of a boss after his fight is a small
  actor of its own (an encounter line's `story`, as the first boss's statue). A look Link wears (a blade's) is a wear
  line's object, streamed by the wear kit only while it's asked for or kept, polled from the wear row's `frameInput` (in
  stopped time too; see [Things on Link's limbs](#things-on-links-limbs)).
- **An OWN body's occasional moves are families.** What a body's actor would carry everywhere it's worn, but uses
  only in some places, is a move family of its own, an overlay loaded only while one of its moves is needed (Mario's
  swimming, climbing and sliding: `En_Mod_Mario_Swim`, `_Climb`, `_Slide`; [Bodies on Link: the body
  kit](#bodies-on-link-the-body-kit), "Mario's move families"), one up at a time and spawned only after
  `ModBoss_RoomForActor`, so the worst moment pays the largest family, never the sum, and a tight heap only refuses
  it (his move then Player's own, counted). The triggers that ask for one stay in the body's actor (Mario's
  `En_Mod_Mario`, whose budget pays for them wherever he's worn); everything in one overlay was rejected (the three
  together at every Mario moment), and so was one family overlay for all three (the sum while any one is needed).
  Adding one: [adding-things.md](adding-things.md), "A move family". A look an OWN body draws only some of the time
  is the same kind of overlay (Mario's far body, `En_Mod_Mario_Far`: spawned only while he's far and with room for it
  and its piece, handing his draw its lists), never code its body's actor carries everywhere.
- **The code segment's budget warns, never fails** (the user's decision, "no main code limit"). Past it,
  `check_sizes.py` prints a WARNING with how far over, the headroom the measurement left and where it was tightest,
  and what's at risk first, and check.sh passes. That's the RAM speaking, not a rule of the build's: an emulator gives
  the game the same 8 MB as the console with the Expansion Pak, so every byte over still comes off the actors' heap in
  every scene, and CI's memory route, whose floor fails a run that's short, is the real test. Raising the line quiets
  nothing once it's measured (the budget is the measurement's): never quiet the warning by raising it; make room, or
  measure again.
- **The code segment is compiled small.** Its own files (`src/code/z_mod_*.c`) are compiled without loop unrolling
  (IDO's `-Wo,-loopunroll,0`: only their size and speed change, never what they do). The flag's one home is the
  mod-owned `src/mod_build.mk` (`MOD_CODE_IDO_OPT`, and its pattern line `$(BUILD_DIR)/src/code/z_mod_%.o: OPTFLAGS +=
  $(MOD_CODE_IDO_OPT)`), which the decomp's Makefile includes inside its IDO block (one line of the patch); check.sh's
  IDO compile and `tools/check_memory.py --static` read it from there, and check.sh fails when the three disagree.
  Overlays keep the decomp's flags (their bytes are paid only while their actor lives). An overlay that's resident in
  every scene or loaded at the tightest moment may be given IDO's `-O3` the same way (a line of its own in
  `src/mod_build.mk` and its pattern line, `OPTFLAGS += ...`: the last level given wins, and the whole-file pass folds
  the helpers each calls once into their callers), held to one home by a
  `same_ido_flags` line of check.sh beside the code segment's; again only size and speed change.
- **A heavy new moment gets a scenario** in the memory route (`MEMORY`, `tools/playtest/route.py`; a trial thing's
  from its own trial step, with `memory_window`), and a part that adds code measures again (a CI run, or locally
  `scripts/measure.sh`, then `tools/mod_memory.py --measured`).

**How it's worked out.**

- **Where the 8 MB go** (the vanilla game, from the decomp's tables): boot; dmadata, a 16-byte line for each file in
  the ROM; the code segment with its `.bss`; the buffers (the graphics pools, the RSP's, the audio heap); then the
  **system heap**, up to the framebuffers (`FRAMEBUFFERS`). The system heap keeps for good the register editor, the
  depth and work buffers and the RSP's output buffer (with their nodes, `system_heap_kept()`), then the running game
  state (PlayState); what's left, less a node, is play's arena (`GameState_Realloc`, `play_arena()`). **The mod's
  keeps the depth buffer alone** (`src/code/graph.c`, the patch): the lo-res work buffer (motion blur's saved frame,
  the wipe5 transition's, the crash screen's) lies in the high framebuffer's spare instead, `gHiBuffer.D_80784600`
  past the screen-sized image the game writes at its start (the Lens of Truth's copy, the screen's shrink at a day's
  end, the pause and the pictograph's coverage), which nothing else touches in the 8 MB layout but the Bombers'
  notebook's hi-res framebuffer. It's centred in what that image leaves (`MOD_WORK_BUFFER_GAP`, about 22 KB, before
  it and after it, before lo-res framebuffer 0: a video plugin that reads a colour image's height loosely never takes
  two of them for one), `include/buffers.h` asserting both gaps; a motion blur on as the notebook closes starts again
  (`z_play.c`) rather than blend what the notebook left. Play's arena is `WORK_BUFFER_BACK` larger than the
  game's for it, in every scene, on the console and every emulator alike (`check_memory.py` prints it beside the
  code's cost). The rest of the fixed blocks are in use: the register editor's registers are the game's own tunables,
  the RSP's output buffer is its FIFO in both modes, and the kaleido area holds Player's overlay. Play takes from
  its tail what every scene has (`every_scene()`: the **kaleido area**, as large as the larger of the pause menu's
  overlay and Player's, which take turns in it; the save buffer, the text box, the soft sprites, the matrix stack, the
  day's and the C buttons' textures, the map's segment) and each scene's **object space** (`OBJECT_SPACE`, larger in
  the scenes of `OBJECT_SPACES`: Clock Town's four, Termina Field, the Milk Bar; what a room's objects leave of it is
  gameplay_keep, the scene's sub-keep, Link's object, each object of the room's list and, where Epona can be ridden,
  hers, each 16-aligned, `scenekit.object_space`, which `tools/kit.py room` prints per room and which equals the
  emulator's reading in the scenes the play test measures), then the scene's own file, rooms, collision and sky and the
  interface's textures; what's left is the **actors' heap** (the ZeldaArena, `left_for_scene()`): every actor, every
  actor overlay while one of its actors lives (loaded whole, its relocations and `.bss` too, in one free block), effect
  overlays, skeletons' tables and the mod's object streams. An actor's overlay and what it allocates are paid for only
  while it lives, and a boss's looks are objects of the mod's own streamed in beside it (the first boss's,
  `tools/gen_first_model.py --object`, `BossFirst_UpdateLooks`), one at a time.
- **What the mod takes** (`STATIC`): every byte the code segment grows (code, data and `.bss`: the mod's modules, the
  patch's lines in the game's code files and the tables they size), each file the ROM gains (its dmadata line), every
  byte Player's overlay grows (it's the larger of the two in the kaleido area: its lines and their relocation table,
  only those against its own symbols, as `tools/fado` keeps them) and Player's own growth, **in every scene**.
  `tools/check_memory.py --static decomp` works it out again without a ROM: every C file of the code segment compiled
  with IDO in a vanilla copy of the decomp and in the patched one, against the stub asset headers only in both trees
  (never the ROM's or the build's, so it reads the same with a ROM extracted or without), their sections laid out
  16-byte aligned as the linker does (about 15 seconds; run it by hand after changing the patch or adding a module;
  `--block` prints the `STATIC` block to paste). The C files that don't compile against the stub headers in both trees
  are left out and named (the patch changes none of them), so the map is the full account; its report prints
  `STATIC` beside its own number. check.sh's size budget (`check_sizes.py`) sees only the mod's own objects.
  `VANILLA_MEASURED` is a measurement against the vanilla game (a plain decomp build whose ROM is the user's and the
  mod's, each in the title screen's attract demo): the actors' heap smaller by about the map's account in each of its
  scenes. The disguise's module spawns its actor only while a mask with a character is worn (`z_mod_disguise.c`), so
  `EVERY_SCENE_ACTORS` is empty and its overlay is free while none is worn. A player can still put one on at the
  tightest moment (every disguise is allowed in fights), so the memory route's lowest moment puts one on once its boss
  is in (its module spawning the disguise mid-scene, the moment's `holds` failing it as memory if it finds no room) and
  is measured with its overlay.
- **The build's account** (`tools/check_memory.py MAP`, run by the CI build on `decomp/build/n64-us/mm-n64-us.map`
  after linking: the full account): the code segment with its `.bss` (the mod's modules in it as linked), dmadata,
  the buffers, the system heap and the kaleido area against the vanilla game's, what that leaves every scene by object
  space, the mod's actor overlays as loaded (relocations and `.bss` included) and the mod's scenes' files, into the
  run's summary and `memory.json` (numbers only). It fails when the system heap is under its floor
  (`system_heap_floor()`; the kaleido area's growth since the measurement raises the floor by as much). Locally, after
  `scripts/build.sh`: `python3 tools/check_memory.py decomp/build/n64-us/mm-n64-us.map`.
- **What nothing reaches** (`python3 tools/check_memory.py --unused [BUILD_DIR]`, after `scripts/build.sh`; a
  "skipped" line without a build): the mod's code-segment functions no relocation reaches from outside the mod's
  `.text` (the game's code, the overlays, the mod's own tables), each unreached global and static piece (IDO gives a
  static no symbol: the `.text` no global covers, split where a call or an address lands) with its bytes and file,
  tagged with who names it (a boss template, a trial template, a kit include, or nothing, through `mod_event.h`'s and
  `mod_enemy.h`'s aliases). What's left unreached is mostly the shared state and registries the kits build on (the
  seal's exits, the claims, the quests, the song's teaching). A report, not a check (check.sh runs its self-test on
  objects it compiles).
- **What a scene's rooms bring** (`python3 tools/mod_memory.py --scenes decomp [SCENE_X ...]`, with the user's ROM
  extracted; a "skipped" line without it): each scene of the game's by layer and half-day, its rooms' actors, their
  overlays and the overlays' bytes (the build's map's sizes, or the vanilla game's), its scene file and room buffer
  (`Room_SetupFirstRoom`'s rule), and an estimate of what's left, then every scene ranked. The estimate is for
  ordering only (it's well above what the emulator measures free: actors' instances and what they allocate aren't in
  it); Termina Field by night ranks heaviest by far, so the memory route measures its boss moments there by night.
- **The play test's measurement** (its **memory route**, `MEMORY` in `tools/playtest/route.py`'s part
  `route_parts/routes.py`, last on every route): the scenes with the largest object spaces (Clock Town's four on the
  second and third days at noon, the Milk Bar on the first night: the clock written as the save keeps it, `save.day` and
  `save.time`) and the heaviest moments the mod makes, each set up as the game keeps it as the warp in is under way
  (`Runner.warp`'s `setup`: the scene left can't act on it, as its clock's actor, the kit's encounters and its side
  cutscenes wait for no transition and the march's Giants for no scene being left, and the scene coming reads it as it
  starts; a set-up written before the warp would run a dawn or a dusk, or the Giants' rising, in the scene left): the
  Giants seen from South Clock Town (their view, the march over on day 2: ovl_En_March and `object_giant` streamed in),
  the first boss burning South Clock Town (entered by the south gate, spawn 1, as his story sends Link in; its camera's
  sight noted against the town's static collision with the user's ROM extracted: `watch_sight`,
  `scenekit.Collision.crossings`, numbers only), at his camp on Great Bay Coast, in his flyer and out of the lower arena
  in Termina Field (and his rise out of it, to his fight's start: "The play test" above) (his story's stage written
  where his boss save line keeps it: the kit's session stage, a static, which has no symbol, as no static of IDO's has,
  and which the play test finds through the build's relocations, the one `.bss` static `ModBossSave_Stage` reaches by a
  `%hi`/`%lo` pair against its section: `mm.Elf.statics_of`), his statue there with the Giants walking
  (`WEEKEVENTREG_MOD_MARCH_STARTED` by its registry name; the statue, `Obj_First_Statue`, waited for), the second boss's
  storm on top of that (the Song of Storms played on the ocarina note by note, its buttons the game's own table's,
  `gOcarinaSongButtons`: free play hears it, the mod's `onOcarina` lets it through and the kit takes it; the two with
  the companion out too, the real song's rain, `ovl_En_Okarina_Effect`, among what's loaded; its staff never coming up,
  the song handed to the scene as the game hands a played song, `msgCtx.lastPlayedSong` and the ocarina's EVENT mode for
  a few frames, under a named skip in the step's notes, "Storms by hand-off"), Link's flyer (its keys' flag and C-Left,
  then C-Left pressed), Link as the third boss's colossus in the field, alone and with the Giants walking (the head's
  flag and C-Left, out from the gate, then C-Left pressed), and the katana in Link's hand in the field by night (chosen
  as the warp's set-up, its look waited for: `blade_look_in`; and chosen too for the second boss's storm by night, his
  look beside the katana's, the choice put back after); the longest set pieces (the burning town, the second boss's
  storm) come last, so a crash in one leaves the rest measured. Each is waited for (its actor among the actors), then
  sampled every 4 frames for a while (text boxes closed, Link not waited for): a scenario of the report with its lowest
  largest free block, free total, object space and actors, and the actor overlays loaded at its worst moment. Its
  moments are the normal build's (`LAYOUT`'s names); a trial thing's heavy moment is measured by its own trial step
  calling `memory_window(r, label, frames)` once it's there. A moment that's heavy for what's streamed in (a boss's
  look) names it (`holds=(kind, what, test)`: the third boss's looks by `BossThird.lookReady`, Link's colossus's by
  `EnColossus.skelReady`): waited for before it's sampled, asked at every look, and never there or lost on the way fails
  the step by its kind, measured all the same (a moment measured without its look would read high and pass); `holds` may
  be a list, each waited for and asked on its own. What Link does while a moment is sampled (ghosts thrown, a charge let
  go) is its `drive` (`memory_scenario(..., drive=)`, `memory_window(..., drive=)`: a generator run a frame a frame
  beside the sampling, its failures the step's). Phase 7's moments come right after the second boss's storm by night
  (`AWAKENED_MEMORY`, `route_parts/memory.py`), each beside its twin without Ocarina of Time's pieces (the look refused,
  the ghosts the game's beam): the awakened Master Sword chosen by night, its ghosts thrown once the second boss's in
  and the disguise mask put on while they fly (the watcher's overlay kept by its ghosts beside the disguise's: the
  transient a player can make, since a disguised Link can't draw a sword); the same by day with no disguise, ghosts
  thrown and a full charge let go while it's sampled (the second boss's fight on, so the Flash Chain is refused and the
  step says so); and Termina Field by night outside any fight, a chain run on two of the field's own Chuchus and sampled
  while it runs. A window samples only the moment's own scene: Link out of it or a transition under way (a loading
  plane, an exit) stops it there, the step failing as `place` (`scenarios[].left`), and the storms start out from the
  field's gate, its loading plane behind Link (`walk_out_from_gate`). A step of `MEMORY` that measures a moment it isn't
  named after says so (`Step(..., moment=...)`: the third boss's fight measures `THIRD_OUT`), so `--measured` finds it.
  Its first step puts the charm on (`MEMORY_SETUP`, empty in this kit: its pouch flag and its worn byte written, as its
  C button leaves them), so every moment Link's human and unmasked in measures with its look in the actors' heap (each
  moment notes whether it was in at its lowest), and none that makes him another form, masks him or hides him in the
  third boss's colossus; `memory_done` puts it back as it was, and `--only` puts it on before any moment it runs
  (`route.memory_moments()` are the moments, those two steps aside). A boss brought in beside a waiting one is a moment
  of its own ("the second boss summoned beside the third boss's colossus, the companion out, the Giants walking": it
  fails as `yeren` if the second boss never comes or is ever listed beside the third boss: the encounters' making way,
  "Boss encounters" below), and the simulation keeps the order (`MemorySim.second_beside`: a newcomer spawned with the
  waiting boss listed leaves its bytes a hole once it's gone; `boss_late=True` plays the old order); the third boss's
  whole fight is on the normal route, measured in phase two with both his looks in ("the third boss out of his colossus,
  its body beside him"), so `--measured` takes his heaviest moment from a normal run. The run fails when the lowest
  largest free block anywhere goes under the margin or the object space runs over (`FLOORS`); the summary ends with the
  headroom: the lowest largest block less the margin. The trial route's floor is the margin less the trial build's own
  room (`TRIAL_ROOM`, `TRIAL_FLOORS`: the trial's scenes, item, quest, place lines, solids gallery and the rest), since
  it plays the normal route's moments in a bigger build; only the normal route's measurement sets the budgets. The
  system heap's floor is the trial build's less the same room (`tools/check_memory.py --trial`, which CI's trial build
  passes). `TRIAL_ROOM` is measured from a normal and a trial build's maps (`tools/check_memory.py`'s cost of each),
  rounded up, and measured again whenever the trial gains a piece: under the trial's real room, its floors would be
  stricter than the margin. **The engine's fixed lists** are read beside the heaps (`mm.py`'s `LAYOUT` rows of
  `GraphicsContext`, `TwoHeadGfxArena`, `CollisionCheckContext`, `EffectSsInfo` and `DynaCollisionContext`, checked by
  IDO like the rest): every frame in play the five display lists' fill at the frame's end (`Game.gfx`: the head's
  display list plus the tail's matrices and vertices, read only when every list's head follows its `gSPEndDisplayList`,
  a frame whose picture is still being drawn skipped and counted, one inside its update deferred: "Only a finished
  update" above) and the colliders set that frame (`Game.colliders`: AT, AC, OC), and at each look at the heaps the soft
  sprites in use (`Game.effects`) and the scene's solid budget as `ModSolid_Fits` counts it (`Game.dyna`: slots,
  polygons, vertices and the lists' ends). Their highs are kept over the route (with where) and for each moment, one
  line a moment in `playtest.md`, and the run fails as `memory` past a ceiling (`CEILINGS`): a frame leaving too little
  of polyOpa, polyXlu (the boss kit's own reserves in `ModBoss_GfxRoom`) or the overlay list, or a collider list at its
  end (50 AT, 60 AC, 50 OC: past it the game drops a collider with no word). The soft sprites have no ceiling: a full
  table is the game's own behaviour (a lower-priority effect replaced, or the new one dropped), and the first boss
  burning South Clock Town fills all 100. `mod_memory.py --measured` prints the run's highs beside its block (`highs`).
  **The graphics pools** are the game's sizes, two of them before the system heap (`gGfxPools`), so every byte cut from
  a list is two for the actors' heap. polyXlu and the overlay list stay. polyOpa may shrink only if the sweep's highest
  over every scene is under about half of what's left after the cut, only by the user's decision (a patch line in
  `gfx.h`), with `CEILINGS["gfx_polyOpa_free"]` guarding it on every CI run; but it's guarded only where the play test
  goes (the sweep samples arrivals, not the game's fights, crowds or cutscenes), and an overrun stops the picture there.
  Between the moments the heaps are read every few frames all the same, a warp's fade-out included: the scene going
  keeps updating its actors until its transition is done (`z_play.c`'s `Play_Update`), so what's read then is real
  memory of the scene before, and its place says "(being left)" (the transition's trigger `TRANS_TRIGGER_START`). The
  march's module spawns the Giants' director only in a scene in play and not being left, as the encounters wait
  (`ModBoss_UpdateEncounters`), never into the field going beside the first boss, a moment the game never makes; the
  play test's simulation keeps the old rule to try (`MemorySim(rumbling_waits=False)`: its lowest there, "being left").
- **The budgets** (`tools/mod_memory.py`). `MARGIN`: what the actors' heap keeps in one free block at the worst moment
  of every scenario, for what can still load there that the route didn't see. It's derived from what the game can
  still bring anywhere (`MARGIN_NEEDS`, names only: Link's items and what they spawn, the songs' effects, a bottle's
  contents, Epona where the scene allows her): the largest single one is Epona's overlay (`--check` asserts it fits
  whenever the build's map is there), and where she's already loaded a bomb's blast. `mod_memory.py --margin decomp
  [playtest.json]` prints their sizes from the map, a burst's sum (`MARGIN_BURST`), the soft sprites' overlays, what
  other half-days of the measured scenes bring, which needs each scenario didn't have loaded
  (`memory.scenarios[].lowest.overlays`), and what the margin doesn't cover: the mod's own overlays larger than it or
  than the tightest moment's block. `MEASURED`: a run's numbers (`mod_memory.py --measured playtest.json memory.json`
  prints the block): the memory route's lowest largest block, where it was, the build's system heap and kaleido area,
  and the code then. `--measured` takes only a run that measured every moment of `MEMORY` with every step passed
  (failing under the floor is the one failure it takes; a step skipped as not for the ROM played, a moment of another
  game's pieces on a ROM without them, is neither a failure nor a moment missing) and two files of one build (their code segments compared): the
  heaviest moments are last, so a run cut short would leave every budget too generous. From it: the code segment's
  budget (`check_sizes.py`'s `"code"`, `code_budget()`) is the code part then plus the headroom, and the system heap's
  floor (`check_memory.py`) is the system heap then less it: the same number from both sides. Unmeasured, the code
  budget is `check_sizes.py`'s line, and the system heap has no floor; the play test's floors hold either way.
  `scripts/measure.sh` is the local way: the build's map, the normal route played three times, then `--measured` over
  the runs, which takes the lowest it accepts (and each moment's own lowest of them for its `"scenarios"`, so no
  moment's room is a high reading's) and says whether the budgets change ("unchanged: nothing to paste", or
  "changed: paste the block"); `MEASURED` changes only when they do. An actor overlay's budget is its own line; the
  design's "one that loads in a measured scenario must also fit that scenario's largest block" is checked per scenario
  once `MEASURED` carries its `"scenarios"` (each moment's lowest largest block and the mod's overlays loaded then,
  `memory.scenarios[].lowest.mod_overlays`) and `"overlays"` (their sizes then, `memory.json`'s): `check_sizes.py`
  works out each overlay's bytes in RAM from check.sh's objects as the linker and `tools/fado` lay it out
  (`linked_size`: its sections 16-byte aligned and its relocation table, the map's segment size exactly) and prints
  each moment's room now (`mod_memory.scenario_room`: its lowest then, less the margin, the code segment's growth and
  its own overlays' growth since), a WARNING (never an error, as the code budget's) for each gone below the margin,
  naming what grew. Streamed looks and Player's overlay aren't in that sum (the looks have their own lines;
  `check_memory.py`'s floor sees Player's). Until a measurement's block carries the two keys it prints "no
  per-scenario measurement yet", and the play test's floor catches an overlay that outgrew its scenario's room, in CI.

## The scaffolding: tools/kit.py

A new thing of the mod's needs a line in several lists (an actor: the actor table, the spec, the traits table, a size
budget; an item: the item registry, the save-flag registry, the icons' generator, a handler), and each list forgotten
was a bug or a failed check. `tools/kit.py` writes them all at once, from templates that already keep the rules the
history paid for. It writes only the mod's own files, except the one line still in the patch (an actor's slot), which it
edits in the decomp and saves into the patch at once (as `save-patch` does). Every
command but `save-patch` refuses to run unless the decomp's vanilla files are exactly the patch's: edits not saved
would be swept into the patch unseen, and a decomp older than the patch would put the old patch back (the hash
`scripts/setup.sh` keeps of what it applied tells which). A command works everything out before writing anything, then
prints what it wrote and what's left to do by hand. Then `scripts/check.sh`. Its code is in its parts, one a
command or a few (`tools/kit_parts/`, which kit.py runs in order in its own namespace: one module, as the play test's
`route.py` and `test_playtest.py` are with theirs, `route_parts/` and `test_parts/`).

Every command that makes something the player meets also files its entry in the player's manual (`--side`, `--manual`
and their placing flags, `kit_parts/manual.py` on `tools/manualkit.py`), planned before the command writes anything and
written once it has; `manual` prints the manual's outline, stamps the README's sections' sums into it (`--stamp`) and
files an entry for something made without such a command (`--add`) ([adding-things.md](adding-things.md), "The
player's manual").

| Command | What it writes |
| --- | --- |
| `save-patch` | The decomp's vanilla edits into `patches/0001-mod-hooks.patch`. |
| `slots` | Nothing: the actor table's free slots, unset in the committed decomp (`DEFINE_ACTOR_UNSET(ACTOR_UNSET_xx)`; 0x04E is unset only in some versions, and the game names its id, so it isn't one) and not taken by a `// Mod` line. |
| `new-actor Name --kind prop\|itemaction\|npc\|enemy\|boss\|room_boss\|event\|solid [--traits T,...] [--slot 0xNN]` | Its actor table line in the first free slot (into the patch), `src/overlays/actors/ovl_<Name>/` from `actor.c.in`/`actor.h.in` (or `boss.c.in`/`boss.h.in`, for a boss fought in a room `boss_room.c.in`/`boss_room.h.in`, for a puzzle or an event `event.c.in`/`event.h.in`, for a solid piece with a behaviour of its own `solid.c.in`/`solid.h.in`, for an enemy `enemy.c.in`/`enemy.h.in`), its traits row in id order (`0` without traits; a boss is `GATHER_IMMUNE` and a solid piece `NO_LIFT` unless told otherwise), a starting size budget (24 KB for a boss, 8 KB otherwise: set it from its size once it's built), for a boss in the open an input owner for its challenge (priority 1, last in `sOwners`), for either boss its encounter (off) and save lines, for an event its place flag (a `cycle` row of the save-flag registry's `PLACES`, `mod_flags.h` written again), for a solid piece its shape (a stand-in in `tools/gen_solid_pieces.py`'s `SHAPES`, written to its own `<file>_piece.inc.c` with `--shape`, and its `check_generated` line), and `spec/mod_overlays.inc` again. |
| `new-actor Name --kind npc` | A person (6.3): its overlay from `npc.c.in`/`npc.h.in` (on the conversation kit), its six texts and Tatl's hint on it written as `new-text` writes them (its greeting a three-choice box; their defines in its header), its gift's place flag (`MOD_PLACE_FLAG_<NAME>_GIVEN`, a `cycle` row), traits `0` (a person), an 18 KB starting budget, and its model's generator `tools/gen_<name>_model.py` from `person.py.in`, its file written and its `check_generated` line; it prints the place line that puts it in a room. |
| `new-actor Name --kind event --solid\|--keep\|--object O\|--foreign P` | An event's variants (`event.c.in`'s `@if` blocks): `--keep` its place flag a `keep` row from the free keep bits; `--object` drawing an object of the mod's own; `--foreign` drawing a piece of another game's under `ModForeign_Has`; `--solid` a seal Link walks into, a `DynaPolyActor` on its own shape (a line of `src/mod_solids.def`, a stand-in block in `gen_solid_pieces.py`'s `SHAPES` as for a solid piece, traits `NO_LIFT` unless told otherwise) put on by `ModSolid_Attach` while it stands, asked again every frame it's refused (never killed, never let through), and taken off as it gives way and in Destroy; no chest. `--solid` goes with `--keep` and `--object`, never `--foreign`. |
| `new-actor Name --kind npc --schedule`, `--shop` | A person with hours (6.4: `npc.c.in`'s `schedule` blocks, on the schedule kit: its table and paths) or a shopkeeper (its `shop` blocks, on the shop kit: its stock, its counter's items; a shopkeeper's nine texts and Tatl's hint instead of a person's, its once-ever item's place flag a `keep` row, `MOD_PLACE_FLAG_<NAME>_SOLD`), or both; 4 KB more starting budget for each. |
| `new-module name` | `src/code/z_mod_<name>.c` and `src/mod_<name>.h` from `module.c.in`/`module.h.in` (a state struct, `OnSceneStart`, `OnCycleReset`, `UpdateWorld` in `frameWorld`), its `spec/mod_code.inc` line, and its row at the end of `sModules` but above the music arbiter's, which stays last. |
| `new-item NAME --fight allowed\|refused [--can F,...] [--forms ...] [--module m]` | Its line at the end of `src/mod_items.def` (so the next id), its pouch flag in the first free week event bit (`tools/mod_flags.py`, `src/mod_flags.h` written again; it stops when none is left, since the pouch's flags are week event flags: they'd have to move into `modSave` first, a migration), a stand-in icon and name in `tools/item_<name>.py` from `item.py.in` with its line in `gen_item_textures.py`'s `ITEMS` (the textures written again), and its C button's `use` in its module (`--module`, or a new module named after it), which the item registry includes. |
| `new-ability power\|item\|mask\|disguise NAME --fight ... [--can ...]` | A line in the ability registry (`z_mod_ability.c`), after the others of its kind; a power is also a new `ModPower` before `MOD_POWER_COUNT`. A game item or mask must be one of the game's; a pouch item's line is its `mod_items.def` line. |
| `new-text DEFINE "box"... --header src/mod_x.h [--tatl] [--wrap [N]]` | The message at the first free id of 0x3E00-0x3EFF (at the end of `assets/text/mod_message_data.h`) and its define in the header, after its others. It refuses characters the font hasn't got. `--wrap` breaks lines at the box's width (or at N px) and boxes at four lines, by the font's own widths (`sNESFontWidths`, `tools/textkit.py`); without it a line wider than its box is refused, as check.sh refuses one. `--from 0xNNNN [--to 0xNNNN]`: the first free id of a band instead (a part's own, so parts built beside each other never take one id), refused when the band has none left. |
| `new-text ... --choices C1 C2 [C3]`, `--event`, `--tatl-hint` | A question (6.3): its choices the last box's last lines in green after `TWO_CHOICE` or `THREE_CHOICE`, the question in the lines left (with `--wrap`, a question too long moves its first lines into a box before it); a box ending in `EVENT`, waiting for its actor; or Tatl's hint on an actor, the define `MOD_<FEATURE>_HINT_<NAME>` the next hint id from 0x65 and its message 0x1900 plus it, in Tatl's box. |
| `new-seq name --restore\|--no-restore` | Its composer, `tools/gen_<name>_theme.py` from `theme.py.in` (a stand-in tune on `seqkit`), the `.seq` it writes, its `check_generated` line, its `spec/mod_sequences.inc` line, and its `DEFINE_SEQUENCE` line (`NA_BGM_<NAME>`, with `SEQ_FLAG_RESTORE` or not) at the end of `src/mod_sequence_table.h`, which the game's sequence table includes after its own lines. |
| `new-place add\|skip\|replace\|door\|exit\|transition SCENE_X [--room N] [--actor ...] [--new-actor ...] [--params P] [--pos x,y,z] [--rot x,y,z] [--new-pos x,y,z] [--exit N] [--to SCENE,spawn]` | A line of the scene additions table above its end, from `place_line.c.in`: its object its actor's profile's, a door's exit the scene's next free one from 0x40, `exit --new` a threshold's new exit (0x12, `MODPLACE_NEW_EXIT`), its condition the scene alone (on its first layer). It's checked as `check_places.py` checks the table before anything is written. |
| `new-solid NAME --does still\|move\|turn\|rise\|floor_switch\|heavy_switch\|crystal\|fall [--shape S] [--speed N] [--travel x,y,z]` | A line of `src/mod_solids.def` above its end (a piece of the kit's overlay, `MOD_SOLID_<NAME>`: speed and travel from its behaviour when not given), a stand-in shape (a stone block, a function of its own) in `tools/gen_solid_pieces.py` when its shape is new, and the overlay's `solid_pieces.inc.c` written again. |
| `new-scene name [--title "..."]` | A scene of the mod's own, `mod_<name>`: its line at the end of `src/mod_scenes.def` (the next scene id and entrance scene), its description `tools/scenes/mod_<name>.py` from `scene.py.in` (a stand-in stone hall with a passage out, the way back), its files written by `tools/gen_scenes.py` with their `check_generated` lines, the entrances and `spec/mod_scenes.inc` again, and with `--title` its title card's message (as `new-text` writes it, its define in `src/mod_scene_titles.h`). |
| `new-model name --from assets/models/<file> [--object\|--solid\|--room] [--actor Name]` | A model made in Blender, imported: its description `tools/models/<name>.py` from `model.py.in` (what the file has, a line for each material), the import tried first (its refusals stop it), and where it goes: an actor's own model (`--actor`, into the actor's overlay, or later `new-actor ... --model`), an object of the mod's own (`--object`: its line at the end of `src/mod_objects.def`, its file and header in `src/objects/object_mod_<name>/`, `spec/mod_objects.inc` again), a solid piece's shape (`--solid`: a line in `tools/gen_solid_pieces.py`'s `SHAPES`) or a room (`--room`: `imported_room` in a scene's description), each generated file with its `check_generated` line. |
| `new-model name --object --modelkit [--about "..."]` | An object of the mod's own built in Python: its generator `tools/gen_<name>_model.py` from `object_model.py.in` (a stand-in shape on `modelkit`: a smooth egg with a band split from its own mesh; its `--object` and `--header`), tried first outside the tree (it must write both), then the object's lines as `--object` writes an imported one's (its line in `src/mod_objects.def`, `spec/mod_objects.inc` again, a starting size budget), its file and header written by the generator, each with its `check_generated` line. Refused with `--from`, `--solid`, `--room`, `--rig` or `--actor`, and for a name whose generator is there already. The charm's look began so. |
| `new-actor ... --model name`, `--object name` | An actor whose template draws one (has the `@if model` / `@if object` blocks: `actor.c.in`'s prop and item action today; any other kind is refused, read from its template) that draws an imported model: its own (the description's actor set, `<name>_model.inc.c` written into its overlay with its `check_generated` line), or an object of the mod's own (its profile naming `OBJECT_MOD_<NAME>`). |
| `new-model name --rig [--object] [--actor Name]`; `new-actor ... --skeleton name` | A skeleton built in Python (`tools/templates/rig.py.in`: a stand-in puppet) as `new-model` writes an imported one (a glTF with an armature is a skeleton too); an actor of a kind whose template animates one (`actor.c.in`'s) on the skeleton kit, its joint tables in its struct, its skeleton's `<name>_model.inc.c` and `<name>_model.h` written into its overlay (or its profile naming the object). See [Skeletons and animation](#skeletons-and-animation). |
| `new-actor ... --object name --stream`, `--skeleton name --stream` | A prop or item action that streams the object of the mod's own it draws (or whose skeleton it animates) into a buffer of its own while Link is near (`tools/templates/stream.c.in`, on the look kit's `ModLook`), its profile `GAMEPLAY_KEEP`: spawned in any scene, its stand-in flame drawn until its look's in. Refused for another kind, or a model that isn't an object. |
| `new-foreign oot_<what> --from oot --kind object\|data --object OBJECT_X [--reads SEG=OBJECT_Y] [--draw S,...]` | A piece of another game ([Pieces of other games: the fill](#pieces-of-other-games-the-fill)): its line at the end of `src/mod_foreign.def` (the next id), its description `tools/fills/<name>.py` from `foreign.py.in` (its roots to fill in), and its hole: an object of the mod's own (its `src/mod_objects.def` line, its file written by `tools/foreign.py hole`, uncompressed, a starting size budget) or a data file of its own (`spec/mod_foreign.inc`). Then `tools/foreign.py write` with the user's ROM writes its program and header. |
| `new-actor ... --foreign PIECE [--root ROOT]` | A prop or item action that draws an object piece of another game's (`actor.c.in`'s `@if foreign` blocks): its profile naming the piece's object, its Draw asking `ModForeign_Has` first, the segments the piece's program maps for its drawing actor set to `gEmptyDL`, and `ROOT` drawn (a display list among its program's roots; the first without `--root`). Refused for a data piece, a piece without its program, or with `--stream`. |
| `new-song NAME --notes <v><v --does note\|warp\|module [--to SCENE,spawn] [--module m] --fight ... [--can ...] [--known \| --untaught] [--title "..."] [--teacher Prefix_Name]` | An ocarina song: its line at the end of `src/mod_songs.def` from `song_line.def.in` (the next id from 0x40; a warp is `MOD_CAN_TRAVEL` by itself), checked as `check_songs.py` checks them before anything is written; its learned flag, a `keep` row of the save-flag registry's `PLACES` (`MOD_PLACE_FLAG_SONG_<NAME>`, `mod_flags.h` written again; none with `--known`); its teaching text (`MOD_SONG_TEXT_<NAME>` in `src/mod_song.h`: its title, and its notes in the buttons' glyphs; none with `--untaught`, a song Link knows from his own story, learned with `ModSong_Recall`, the line's comment and the flag's row saying so, `--teacher` and `--known` refused with it); a module song's `onSong` stub in its module (made if it's new), whose header `z_mod_song.c` includes; and with `--teacher` a person who teaches it: the lines `new-actor` writes for its plainest kind (`--kind prop`: the table line, traits row, budget and spec), then its files from `song_teacher.c.in` (an NPC: `ACTORCAT_NPC`). |
| `new-game-song NAME --song S --scene SCENE_X\|any --does note\|warp\|module\|refuse --fight ... [--to SCENE,spawn] [--module m] [--when Fn] [--say "..." [--tatl] [--text-from N --text-to N]]` | A song of the game's taken in one place: its line at the end of `src/mod_game_songs.def` from `game_song_line.def.in` (a refusal's text new-text's, `MOD_GAME_SONG_TEXT_<NAME>`, Tatl's box with `--tatl`, in a part's band with `--text-from`/`--text-to`; `--when`'s header included by `z_mod_song.c`; a module's `onSong` stub as `new-song` makes one), checked as `check_songs.py` checks them before anything is written. |
| `new-voice NAME --for ACTOR_X [--when Fn] [--then-theirs] [--say "..."]` | A game person's talk of the mod's: its line at the end of `src/mod_voices.def` and its table above the marker in `ovl_En_Voice/voices.inc.c` from `voice_table.c.in` (its box once a cycle, then the end or his own talk), its text (`MOD_VOICE_TEXT_<NAME>_1` in `src/mod_voice.h`) and its "said" flag (a `cycle` place flag row), checked as `check_voices.py` checks them. |
| `new-actor ... --kind npc --remake ACTOR_X` | A person remaking one of the game's: the npc template with its body (an implied `--body`), category, flags, cylinder, scale, focus and traits row read from the vanilla actor's file, and a `// Mod: remakes ACTOR_X` line (`check_places.py` wants a REPLACE line putting it in that actor's place). |
| `game-text ID\|GI_NAME` | Nothing: a message of the game's, read from the user's own extracted ROM with `tools/textkit.py`, printed as numbers only (its box type, icon, boxes and lines a box, its choice and last code); a `GI_` name is the text Player shows for it (`z_player.c`'s get-item table). For a play-test step that reads through one. |
| `font [N]` | Nothing: the game's soundfonts, read from the user's own extracted ROM (`decomp/extracted`) with `seqkit.game_font`, printed as numbers and the decomp's names: without N one row a font (its instruments, drums, effects, sample bank, cache policy); with N each instrument's program and define (`SF<N>_INST_k`), envelope and samples by note (rate, length, looped or one-shot), each drum's notes, sample and pan, each effect's number and sample, and for fonts 0 and 1 the lines of sequence 0 that use each instrument. |
| `room SCENE_X [room]`, `room --all` | Nothing: what a scene has, read from the user's own extracted ROM (`decomp/extracted`) with `tools/scenekit.py`, printed as numbers: Link's spawns, the doors between rooms, its paths (as far as the file shows them: a person's `MODPATH_SCENE(n)`), each room's objects and actors by layer (index, `ACTOR_` name, place, rotation, params, half-days), and the exits its floors and actors name with where they lead. `--all` checks no actor of any scene names an exit from 0x40 (by its type: `scenekit.EXIT_PARAMS`, which every actor reading `setupExitList` has a line of), and fails when one does. |
| `oot scene SCENE_X\|room SCENE_X N\|object OBJECT_X\|collision SCENE_X\|collision OBJECT_X OFF\|skel OBJECT_X OFF\|dl FILE OFF...\|piece NAME [--rom PATH] [--draw S,...] [--reads SEG=OBJECT_X] [--limb lod\|standard] [--pack]` | Nothing: Ocarina of Time read from the user's own ROM (US 1.0: `--rom`, else `MOD_OOT_ROM`, else one in `rom/`) with the readers ([The readers of other games' ROMs](#the-readers-of-other-games-roms)), printed as names, counts, offsets and hashes only: a scene's header, rooms, spawns, doors between rooms, light settings and collision (each surface type's fields, the floors that carry Link into an exit, and whatever means something else in MM); a room's shape, objects and actors and its lists walked; an object's file; a skeleton's limbs and their lists; display lists in a file walked (`--pack`: packed into one piece and audited); a piece of the quest's (its description, `tools/fills/<name>.py`) packed: its size, program, segment references before and after, and roots. |
| `sm64 geo [MODEL] [--lod high\|medium\|low] [--case FUNCTION[:PARAM]=N] [--wings]\|dl ADDRESS... [--model N]\|anims [N...]\|sounds [BANK...] [--rom PATH]` | Nothing: Super Mario 64 read from the user's own ROM (US: `--rom`, else `MOD_SM64_ROM`, else one in `rom/`) with the readers ([The readers of other games' ROMs](#the-readers-of-other-games-roms)), printed as names, counts, offsets and hashes only: the level scripts walked and a model's load (Mario's by default: his geo layout and the segments it's in, with their ROM ranges and sha1s), its geo layout's commands and functions, and its body at a level of detail (each switch's case, which `--case` changes): the animated parts with their parents, lists and triangles, drawn in the game's order with one Fast3D state; lists walked; Mario's animation table; the sound banks, and with a bank each sample's frames, book, loop and loop state in the ROM. |
| `list items\|abilities\|flags\|text\|owners\|modules\|traits\|songs\|music\|places\|solids\|scenes\|ocarina\|quests\|games\|all` | Nothing: what's in one of the mod's lists, read from the list itself (the pouch's items and the next id; the ability registry and its flags; the save-flag registry, the free week event bits and `modSave`'s fields; the messages with their defines, and the free ids; the input owners by priority; the dispatcher's modules and their points; each actor trait and who has it; the mod's songs and the free sequence slots; the music arbiter's owners; the scene additions table's lines; the place flags and the free ones with the save flags; the solid pieces, and each shape's collision polygons and vertices; the mod's own scenes, their ids, rooms, spawns and exits; the mod's ocarina songs, their ids, notes, flags and what each does; the quest log's quests and the minigames, with their slots in the save). The docs point here rather than copy them. |
| `list objects` | Nothing: the mod's own objects with their ids, and the imported models with where each goes. |
| `new-actor En_Name --kind minigame [--quest NAME]` | (6.10) The actor as above from `minigame.c.in`/`minigame.h.in` (a person who starts a minigame on `ModGame` when Link talks to him), with his line at the end of `src/mod_games.def` (his best score's slot), his three texts (as `new-text` writes them, their defines in his header) and the quest he begins and finishes. |
| `new-actor En_Name --kind blade_fx --blade LINE [--flat]` | A blade's effects' actor (phase 3): the actor as above from `blade_fx.c.in`/`blade_fx.h.in` (`ACTORCAT_SWITCH`, its params the line, its going test first in its Update, Link's swings read through the swing kit, `src/kit/mod_blade_swing.inc.c`; its traits row `HOOK | JOY | NO_LIFT` unless told otherwise, never `TIME_STOP_EXEMPT`), and the line's `fx` column in `src/mod_blades.def` set to it (`fxFlat` with `--flat`). Refused: a line that isn't there, a column already set, `--flat` on a line that never flattens. `tools/check_blades.py` holds every effects' actor to the template's rules. |
| `new-quest NAME --steps "..." ... [--title "..."] [--cycle]` | (6.10) A quest's line at the end of `src/mod_quests.def` (its nibble of the save), and its steps' messages in a row of free ids (its title in red over each step, the step broken at the plain box's width by the font's widths), their defines `MOD_QUEST_TEXT_<NAME>_<n>` in `src/mod_quest.h`; with `--step-names A,B,...` each step's name too, `MOD_QUEST_<NAME>_STEP_<A>` 1..., and with `--from`/`--to` its texts from a band, as `new-text`'s. |
| `list skeletons` | Nothing: the models with a skeleton, each built: its limbs, its head, its animations and the C names an actor uses. |
| `templates DIR` | For `scripts/check.sh`: every template filled in with a stand-in. |

**The templates keep the rules.** A template follows every rule a feature of the mod's had to learn, each commented
with its commit; keep those rules as the code grows from it, and a rule a template lacks goes into the template
(check.sh compiles them all, `tools/kit.py templates`). The rules they carry today: both culling flags
and `GAMEPLAY_KEEP` (230e826), a passive Init (03abc77, 7d534bc), everything from the actor's own update so a time stop
freezes it (7d534bc, da47a91), a Destroy that ends its camera, hold, theme and fight and clears what points at it
(a883bc7, 518b83d, 34a39a9, 03abc77, 353de84, 5e1cd8d), a colour filter only on itself (353de84), Link asked about with
`ModLink_CanAct` (d7c817d, e4fd13a), what an attack spares asked of the traits table (5a01997, 2d7c42c), a button
through the input arbiter (441f78c, 5e1cd8d), a cutscene started on the frame it was checked (34a39a9, fee29fb) and
from shots already set (8b035a8), and the kit's title cards (22245f6). The boss template is a small whole boss on the
kit (a challenge on A, an intro with its card and theme, a stalk, a stomp with a tell and an opening, a roar that holds
Link through `ModHold`, the health bar, a win that hands everything back): docs/boss-kit.md's steps say what to keep.

## The generators

**The rules.** Generated files (`*.inc.c` models, textures, title cards, music, scenes) come from the scripts in
`tools/`: edit the script and re-run it, never the output. Each generator writes only the path it's given (or its
own by default), headed "Generated by tools/<script>", and every generated file and every generator has a
`check_generated` line in check.sh, which regenerates each and fails when the tree differs. Generators share pieces
only through `tools/modelkit.py`, `tools/scenekit.py`, `tools/texkit.py`, `tools/seqkit.py`, `tools/fillkit.py`
(the patcher: its codecs and the fill's formats, which `tools/foreign.py` and the readers use) and `tools/binkit.py`
(the scenes' binary backend), never by importing each other. A pouch item's icon and pause menu name are its item module's `item_textures()` (below), in the ROM only:
nothing may use their symbols but for their addresses.

Models, textures, title cards and music are written by Python scripts in `tools/`, never by hand, and `scripts/check.sh`
regenerates each one and fails when the file in the tree differs. A generator writes one file (the path it's given,
or its own by default) and starts it with "Generated by tools/<script>". What they share is in six kits, and no
generator imports another (but `gen_item_textures.py`, which collects the items' textures):

- `tools/modelkit.py`: solids, smooth meshes (`Smooth`, with averaged normals, or normals of its own carried through
  its moves), part lists (`S`, `F`, `emit_parts`), bodies described by rings (`RingSurface`, details laid on
  them with `strip_on`), details painted into a mesh (`paint`, `split`, `flat`: below), glows (`glow_disc`), display list and
  vertex output, and the materials: `setup_dl(name, LIT_OPA, comment)` writes a model's setup display list (also
  `LIT_XLU`, `LIT_SILHOUETTE`, `GLOW`, `GLOW_FRONT`; `material()` gives the lines to start a display list with). And
  the game's collision: `collision(name, parts, camera)` writes a `CollisionHeader` from faces with surface presets
  (`SURFACES`; a scene's parts add their exit, camera and light, `SURFACE_EXTRAS`), and `no_camera(name)` its camera
  list (see [Solid pieces](#solid-pieces); `tools/gen_solid_pieces.py` uses them), and `rect()` a rectangle facing a
  way; a room's model is drawn unlit with its light baked in (`Mesh.shaded_dl`, `SHADED_OPA`).
- **Painting** (`modelkit.paint(mesh, colour, layers)`). A detail on a surface (a face's eyes, brows and mouth, a
  tattoo, a stain, a strap, rust on a panel) is painted into the mesh it's on: each layer's outlines (`oval`, `strip`,
  `star`: points on the surface) are laid on the mesh seen from a side (`front`, `back`, `top`, `bottom`, `left`,
  `right`, `around` the Y axis, or `('around', x, z)` round a limb's own upright line), the mesh's triangles cut along
  them (a constrained triangulation per triangle, only where the colour changes, the points on a shared side the same
  for both triangles: no T-junction, nothing left open), and each piece is drawn in its colour, with the whole mesh's
  normals (`Smooth.fixed`), so the light runs across a detail as across the skin. A flat-faced part is painted the same
  way once `flat(faces)` makes its faces a mesh carrying each face's own normal; a layer of colour `None` leaves its
  pieces out, for the face under a part glued onto it (a grille on a truck's nose, the gun's grip in its frame); and
  `split(mesh, colour_of)` colours one loft by bands between its own rings (clothes on a body, a wrap round a hilt),
  never a shell laid over another. Nothing is layered over a surface: a layer a hair above it is the same depth to the
  N64's depth buffer (18 bits kept as a 3-bit exponent and an 11-bit mantissa, an opaque pixel drawn only strictly in
  front: two surfaces less than about a 2,000th of their distance from the eye apart aren't told apart), so it flickers
  through, and where the mesh bulges between its rings it's under it, which the first boss's face did until it was
  painted (2026-11-27); the same day every model's details that `check_layers.py` found too close were painted in or
  stood further off (the flyer, the third boss, the second boss's eye, truck, the revolver, the fire power chest, the
  companion, the crumbling platform). A detail that stands out (an ear, a nose, hair, a horn, a bracket) is a shape of
  its own, set into the surface or meeting it at an angle. Painting costs triangles: each one an outline crosses is cut,
  and its pieces' vertices are sent again for each colour (painting a ribcage's every rib in made it 3.3 times the
  size), so where memory counts a detail may stay laid on (`strip_on`) if it stands well off, at least a twentieth of
  its size across. `tools/check_layers.py` refuses a model that lays one face closer over another (see [Checking changes
  without a ROM](#checking-changes-without-a-rom)).
- `tools/scenekit.py`: the game's scenes as the decomp's tables and the user's ROM have them (for `kit.py room`, the
  map survey and `check_places.py`), and the mod's own: their list, what a description says (`Scene`, `Room`,
  `Spawn`, `Place`, `Light`) and the C the game reads (see [Scenes of the mod's own](#scenes-of-the-mods-own);
  `tools/gen_scenes.py` and `tools/check_scenes.py` use it), and the same files as the game's bytes (`scene_files`,
  on `tools/binkit.py`, with the names `scene_names` reads from the decomp's headers).
- `tools/binkit.py`: the binary backend, an assembler for the C the kits write (its macros, the game's data types,
  IDO's layout of `.data`), in the standard library with no file read (see "Its files as bytes" in
  [Scenes of the mod's own](#scenes-of-the-mods-own)).
- `tools/texkit.py`: the 5x7 pixel font, title cards (`card`, with `check_card_size`: what `TitleCard_Draw` can
  draw), one-line hints (`hint`), IA8 output (`emit_ia8`), and the item icons (`emit_icon`, 32x32 RGBA32) and pause
  menu names (`item_name_tex`, 128x16 IA4).
- Models made in Blender: `tools/modelio.py` reads OBJ, glTF and PNG, `modelkit`'s imported models
  (`Model`, `ModelMaterial`, `imported`, `imported_dl`, `imported_c`, `imported_shape`, `imported_room`) make one what
  the game draws, and `texkit` encodes its textures in the N64's formats (`encode_texture`, `check_texture`,
  `choose_format`, `emit_bytes`); `tools/import_model.py` is their generator (see
  [Imported models](#imported-models-and-objects-of-the-mods-own)).
- `tools/seqkit.py`: note names (`pitch`, `pitch_name`, `pitch_value`, `transpose`, `up`, `triad`), Soundfont_3's
  instruments and drums, `Layer` (`song_layer(length)` gives a song's, checked to fill its loop; a song subclasses it
  for notes it plays its own way), `voice` (a channel as `sequence` takes it, with its `vibrato` and `bend`),
  `channel`, `swell` (a note's envelope as a recording run backwards sounds, by its length and shape), `envelopes` and
  `sequence`, which writes the looping sequence around the channels (with `fonts=` a song may name the mod's own
  soundfont too). And the mod's own sounds (see [Sound effects and the mod's
  soundfont](#sound-effects-and-the-mods-soundfont)): `Sound`, a sound effect's channel and layers in sequence 0
  (`tools/gen_sfx.py` writes `assets/audio/sequences/mod_sfx.inc` from `src/mod_sfx.def` and `tools/sfx/`), the
  instruments' descriptions and samples (`wav`, and `tone`, `bell`, `pluck`, `noise`: `tools/gen_soundfont.py` writes
  the font, its samples' bank, the generated samples and their includes, each file by an option, `--list` naming
  them).
- `tools/fillkit.py`: the patcher (see [Pieces of other games: the fill](#pieces-of-other-games-the-fill)), which the
  fill's tools share: its Yaz0 and MIO0 decoders (the readers' own, `tools/romio/`), the fill table's and the
  programs' formats (`encode_table`, `parse_program`, `format_program`, `check_piece`) that `tools/foreign.py` writes
  the fill table, the holes and the headers with. It imports nothing of the mod's, so it ships as it is.
- Parts shared by two models are a module of their own: `tools/models/second_body.py` (the second boss's rig, whose
  numbers `gen_second_models.py` writes for his actor), `tools/heli_body.py` (the flyer the first boss flies and the
  keys call).

**The pouch items' icons and names** are in the ROM only, never all in RAM, as the game's own are. Each item's
module, `tools/item_<name>.py` on texkit, draws them in its `item_textures()` (never its model generator: the script
imports no generator), and `tools/gen_item_textures.py` writes them all into
`src/code/mod_item_textures.inc.c`, in one section (`MOD_ITEM_TEXTURES`) that a data file of the ROM's,
`src/static/mod_item_static.c` (the segment `mod_item_static`: see
[The ROM layout](#the-rom-layout-and-the-text-table)), includes; the item registry, `z_mod_item.c`, reads one from
there whenever the game loads or draws it (see [The item registry](#the-item-registry)). An item costs 5 KB of ROM
and no RAM for them. The fire power's fire heart is drawn every frame, so it stays in the code segment: its item
module's `hud_textures()`, in a section of its own for `z_mod_mera.c` (`MOD_ITEM_TEXTURES_MERA_HUD`); its attack
hints are its `hint_textures()`, in the ROM file of the HUD's hints (`mod_hint_static`, below). A new item gets an item
module with an `item_textures()` (`tools/kit.py new-item` writes it), a line in the script's `ITEMS`, and its textures' names on its line in `src/mod_items.def`.

## The readers of other games' ROMs

**The rules.** `tools/romio/` reads a ROM of another game the user has (Ocarina of Time US 1.0, Super Mario 64 US)
in memory and gives numbers: names, counts, offsets, sizes, sha1s, and programs of numbers. Nothing it reads
goes into the repo, the patch or a published file, and nothing of it is printed but names, counts, offsets and hashes:
a reader's caller writes only derived numbers (a piece's program, a header of `#define`s). It is the standard library
only and imports nothing of the mod's but `tools/fillkit.py`, whose Yaz0 and MIO0 decoders are its own too, so the
patcher's side can share it. It's a reader, not a generator: it writes no file. Only US 1.0 of Ocarina of Time and
the US Super Mario 64 are read and tested; another version is named from its header and refused with what the mod
needs instead, and a table the reader starts from is checked by its structure before it's read.

- `rom.py`: the three byte orders, what a ROM is (`identify`: a known sha1, else its header's game, region and
  revision), the file table (dmadata, found by its first entry) and a file decompressed on demand, its size checked
  against its entry's. `rom_path(game)` finds the ROM a reader or a test reads: the path given, else `MOD_OOT_ROM` (or
  `MOD_SM64_ROM`), else a file in `rom/` whose header names that game.
- `gbi.py`: the display-list walkers. `Walk`, F3DEX2's: from a root list it follows every call and branch (the
  microcode's 18-deep stack, its 32-vertex buffer) and records every pointer word (`G_VTX`, `G_DL`, `G_BRANCH_Z`'s
  `RDPHALF_1`, `G_MTX`, `G_MOVEMEM`, `G_SETTIMG`, `G_SETZIMG`, `G_SETCIMG`), every byte range a list reads and as what
  (lists, vertices, textures, palettes, matrices, lights), every segment it refers to, its triangles and what draws
  them. A texture rectangle's half-words aren't addresses. It refuses an opcode it doesn't know, a list that runs off
  its file or on past its budget, a load past its file, microcode loaded, a list nested past the stack, and a pointer
  into a segment neither given nor set at draw time (a call into a draw-time segment is counted, not followed). The same
  walk, strict, is the segment audit of a packed piece. `Fast3D` walks Super Mario 64's microcode with the same records:
  the same RDP commands, its own RSP ones (a 16-vertex buffer, `G_TRI1`'s indices ten times the slot, a 10-deep stack,
  the geometry mode set and cleared by two commands), and the lights `G_MOVEMEM` loads, which stay loaded from one list
  to the next: each triangle's material is the lights in force, the combiner and the texture, and a triangle drawn lit
  before any light was loaded is counted. A walk keeps one state over every list it runs, so a body's lists, run in the
  order the game draws them, are lit as on the console. `CallWalk` also records each call into a draw-time segment
  with what draws after it (the cycle type, the combiner's inputs by name, `combine_inputs` and `combine_reads`;
  whether it reads the primitive or the environment colour, and whether the room's lists set either before it): what a
  scene's materials are chosen from (`kit.py oot room`), never a colour.
- `program.py`: a piece's program, the format the fill shares with the patcher (its ops and lines are the module's
  docstring): `copy` runs from a source file, `zero` pads, `reloc` sites (a segment and an amount added: never a word of
  the source), a few `put32` words of the mod's own (at most a sixteenth of the piece and 4 KB), `range` sha1s for
  every copy (a ROM whose file differs elsewhere still passes), the piece's sha1, its segment map (`segment SEG
  own|draw|piece NAME`: a segment another piece holds, a room's segment 2 its scene file's), its `base` ops and its
  roots (a data root with its size, the header's `_SIZE`). `check()` refuses a byte written twice or never, a reloc on a
  word no copy wrote, a copy no range hashes, a segment held by another piece with no base naming it; `apply()` is the
  readers' own run of it, which fillkit's must agree with, and `based()`/`unbased()` its base ops' words moved by the
  pieces' places in their files (fillkit's own, the same).
- `pack.py`: the packer. A piece is named by its roots (display lists, a skeleton and its limbs' lists, a collision
  header, a plain range); it walks them, keeps what they reach (merged into runs, each keeping its source's alignment
  mod 16), lays the runs out in one buffer and writes the program: every pointer word into a packed segment relocated
  to where its target went, roots as offsets in the piece. Other files a piece's lists read through another segment
  (OoT's `gameplay_keep` through segment 4) are packed in as second sources; a pointer into a segment that's neither
  the piece's own, a source's, another packed piece's nor set at draw time is refused. A skeleton's far lists are kept,
  or (`far="near"`) pointed at the near ones. A piece that reads another packed piece's segment is based (`based`,
  each pointer word a reloc even where it moves by nothing, and a `base` op for its own segment and each it reads), as
  is any piece placed past its file's start. Every piece is applied and audited as it's made: it must draw exactly
  what its sources draw.
- `oot.py` (with `oot_names.py`, the public decomp's names for its objects and scenes): Ocarina of Time's tables (the
  file table, the code file's scene table and object table: every one of its 0x192 rows read, the unset ones skipped),
  scene and room headers (an unknown command refused), light settings, room shapes (normal and cullable; a
  prerendered background refused), skeletons (LOD or standard limbs, told by their spacing), and collision: each
  surface type's fields and the polygons' flag bits, against a table of what means the same in Majora's Mask
  (`SURFACE_SAME`, `POLY_FLAGS_SAME`). A value whose meaning differs (a material, a floor effect, property or type MM
  reads otherwise, vIB's 0x4000 and 0x8000) is reported by `Collision.problems()` unless a piece's description maps it.
  The collision's vertices and polygons are read in memory (`floors_at`, `floor_at` as the game's floor check finds
  it, `exit_polygons`), and the scene's spawns, entrances and doors' places, for checking a description's landmarks:
  `kit.py oot scene` prints only which polygon is under each spawn and each exit's polygons, never a position.
  `ObjectPiece` describes a piece made from an object (each of the quest's in its description,
  `tools/fills/<name>.py`), `pack_scene` a scene's pieces (the scene piece takes what its rooms' lists read from the
  scene file; each room piece's pointers into it are relocated into the scene piece), and `ScenePiece` the pieces of a
  scene of the mod's own made from one of OoT's (its scene file's, named after the description, then each room's,
  `<name>_room_N`; all based, packed together once per ROM).
- `sm64.py` (with `sm64_names.py`, the names the designs checked): Super Mario 64 has no file table, so its pieces
  are ranges of the ROM, located by the level scripts that load them. `Scripts` walks them from the entry the boot
  runs, every path (both ways of a `JUMP_IF`, every `EXECUTE` and `JUMP_LINK`) with the segments it has loaded,
  and records each segment load (`LOAD_RAW`, `LOAD_MIO0`, `LOAD_MIO0_TEXTURE`, `EXECUTE`'s) and each model
  (`LOAD_MODEL_FROM_GEO`, `_FROM_DL`) with the loads in force: Mario is group0, segment 4 (MIO0: his lists,
  vertices, lights, textures) and segment 0x17 (raw: his geo layout). `Geo` parses a geo layout as the game runs it
  (every command's size, its call and branch stack, the node levels), and `Body` takes one case at each switch and one
  level of detail and gives the animated parts in order, each with its parent, joint and lists, and the layers' draw
  order; a geo function it doesn't know (`GEO_FUNCTIONS`: what each of Mario's does to the drawing) is refused.
  `draw_body` runs the lists in that order with one `Fast3D` state. `AnimTable` reads Mario's animation table (each
  animation's header, its channels' (count, start) pairs, a frame's pose with the flags' rules for the root), and
  `SoundIndex` the sound banks and their sample files: each instrument's and drum's sounds and each sample's frames,
  book, loop and loop state, where each is in the ROM (the pieces a voice line needs). `Sm64.sources()` gives a
  model's segments as a packer's sources, with the fill's `mio0` and `raw` locators.

`tools/kit.py oot scene|room|object|collision|skel|dl|piece` and `tools/kit.py sm64 geo|dl|anims|sounds` print what
the readers find in the user's ROMs (the [kit.py table](#the-scaffolding-toolskitpy)). `tools/test_romio.py` tests
them all on data it makes, and with the user's ROMs checks the numbers the designs were built on and packs, applies
and audits the proof piece (see [Checking changes without a ROM](#checking-changes-without-a-rom)).

## Pieces of other games: the fill

**The rules.** Pieces of Ocarina of Time and Super Mario 64 reach the game only through the fill, never through the
patch or the repo: each is a hole in the mod's ROM (zeros in the patch, of the exact size its line commits), a
committed program of derived numbers (where its sources are in the other game's ROM, their sizes and sha1s, and its
ops), and the patcher (`tools/fillkit.py`, shipped as `mm-mod-patcher.py` and its page) that fills the hole from the
player's own ROM. A build without those ROMs makes the same ROM and the same `.bps` as a build with them.

- The list is `src/mod_foreign.def`, a line a piece (its name, id, kind, target and size), append only: a line's place
  is its id, which the ROM's table and its marks keep. `tools/kit.py new-foreign` starts one; `tools/foreign.py list`
  shows them.
- A piece's files: its description `tools/fills/<name>.py` (what of the other game's ROM it is, read by
  [the readers](#the-readers-of-other-games-roms)), its program `tools/fills/<name>.fill` (fillkit's format, written by
  `tools/foreign.py write` from the user's ROM and checked by every build that has the ROM), and its header
  `src/foreign/<name>.h` (the places in it the code names, as `#define`s of offsets). An object piece's file is the
  hole alone, an object of the mod's own (`src/mod_objects.def`) left uncompressed; a data piece is a file of its own
  in `spec/mod_foreign.inc`. An object piece may have the mod's own data beside its hole (the description's `MODEL`,
  its modelkit generator: `<segment>_model.c`, linked after the hole, which stays first at offset 0), so what the mod
  draws with it (an aura, a burst) streams with it, nothing of the other game's in it.
- A piece reshaped as it's filled: its description's `xforms` (a run of the object it keeps, a transform of fillkit's
  `TRANSFORMS` and the mod's own numbers for it) become the program's `xform` ops, which the patcher runs on that run
  as it copies (`vtx_taper`: a blade's vertices below a height made narrower toward the tip, the awakened Master
  Sword's; `edit_words`: a run of a game's own code with some of the numbers in it made others, at most a third of its
  words, which only the Zelda maker uses). Each transform is pure and integer-only, refuses a run it can't read whole, and is tested by hand-worked
  cases (`tools/test_fill.py`); a run holding a pointer is refused when it's packed, unless its transform keeps its
  words (fillkit's `keeps_words`: the same length, and every word a relocation lands on left as it was, which the
  patcher checks before it relocates). A reshaped twin of another piece says so (`SAME_ROOTS_AS`), and its roots and
  size must equal its original's, so one draw reads either header.
- Super Mario 64's pieces (`--from sm64`, read by `tools/romio/sm64.py`; `tools/foreign.py`'s reader opens the user's
  SM64 ROM as it does OoT's). A body (`sm64.BodyPiece`, `sm64_mario`): the cases it keeps (each switch's case taken
  on the high level of detail, standing) and the lists the code names, each the one list its part draws in its case,
  found by the reader; every case's lists walked in the game's draw order with one Fast3D state, every ROTATE and
  SCALE on the way to them checked at rest. Its lists are converted from Fast3D to F3DEX2 as they're filled
  (`f3d_to_f3dex2`, a transform that keeps its words: each 8-byte command to its F3DEX2 form, a light's slot to its
  offset, each combiner's cycle 2 made `G_CC_PASS2` for Majora's Mask's 2-cycle fog, its param 0 the 1-cycle
  fallback), and its joints are read from the geo layout into a data root of the piece's own (`geo_joints`, the
  packer's `derive`). Its parts' parents, their count and the geo's own scale are roots of kind `number` (a small
  number the reader derived, its header's `#define`, never a place). The audit after packing walks the converted
  lists as F3DEX2 in the same order, case by case: the same triangles, textures, cycle 1 of each combiner and lights
  in the same slots as the source's, or the piece is refused.
  His far body (`sm64_mario_far`, an object of its own, `OBJECT_MOD_SM64_MARIO_FAR`, streamed and drawn by its own
  overlay, En_Mod_Mario_Far: "Bodies on Link: the body kit") is a body piece on SM64's own
  medium level of detail (`lod="medium"`), its parts and joints the high body's (checked, so it keeps no joints, parts
  or parents of its own: the near piece's serve it) and its head left out (`exclude={3}`: the near head stands in).
  A part left out is still walked in its place, so the state it leaves is the game's, but nothing it reads is kept;
  the audit also proves the kept parts draw the same triangles (their corners, lights and combiner, and the texture
  where cycle 1 reads a texel) with the left-out lists not run at all, so the near head drawn in their place changes
  nothing of the rest.
  His animations (`sm64.AnimPiece`, `sm64_mario_anims`, a data line of the body's family: its target
  `OBJECT_MOD_SM64_MARIO`, so `ModForeign_Absent` takes them as one) are the lines of `src/mod_mario_anims.def`
  (append only: each is a root, `check_foreign.py` holds them to the last commit's), each animation's own bytes read
  whole and laid out a row a frame as they're filled (`sm64_anim_rows`: a 16-byte head, then each frame's 63 channels
  by SM64's own rule, a channel past its count held at its last value), from the first frame the game plays to its
  end. `tools/kit.py sm64 render --piece` draws him from both filled pieces and counts the pixels that differ from
  the reader's drawing (0): the conversion, the joints and the rows each seen right without a build.
- A scene's pieces (kind `MOD_FOREIGN_SCENE`, target the `SCENE_MOD_X` of a scene of the mod's own): a line for its
  scene file's piece, then one for each room's (`<name>_room_N`), all from one description (a romio `ScenePiece`) and
  written together (`tools/foreign.py write`). Each hole is the last thing in its scene's file or room's, after the
  mod's own header (`tools/gen_scenes.py` writes it from the scene's ForeignScene, and its files uncompressed), so the
  piece sits at an offset of its file: its program's `base` ops (fillkit's op 6, `base SEG PIECE`) say which piece's
  hole each segment's relocations count from, its own segment based on itself and a room's segment 2 on its scene
  file's piece; the patcher adds those holes' offsets to the words after the piece's sha1 is checked. A table with a
  piece at an offset, relocations and no base naming itself is refused. The scene's generated files name its pieces'
  places at file scope: its entry asks `ModForeign_Has` of each piece before the game reads it.
- A voice's pieces (kinds `MOD_FOREIGN_SAMPLE` and `MOD_FOREIGN_BOOK`, target the object line of the body they speak
  for, or 0): two lines a sample, its frames' then its book's (`<group>_<sample>`, `<group>_<sample>_book`), from one
  description (a romio `VoicePiece`: Mario's, `tools/fills/sm64_mario_voice.py`, six samples of SM64's voice bank 8),
  each an exact range of the ROM (no padding ops). Their holes are no file of their own but the placeholders an
  instrument of them writes: the frames in the mod's sample bank (the Audiotable segment, sbc's
  `SampleBank_Mod_<NAME>_Abs`), the book's 64 predictor bytes in the mod's soundfont (the Audiobank, sfc's
  `SF41_<NAME>_BOOK_DATA`: the Makefile makes a font's symbols offsets in it, absolute, so the map names only the
  font's start, `Soundfont_Mod_Start`, and `tools/foreign.py fixup` adds the book's offset read from the built font's
  object beside the map), both segments linked at 0 and uncompressed ("Sound effects and the mod's soundfont").
  `check_foreign.py` holds each sample to one instrument's `SAMPLES`, each instrument's to a line, a sample's program
  to its frames' length (the number root `BYTES`) and a book's piece to 0x40 bytes.
- The fill table (`src/static/mod_foreign_static.c`, written by `tools/foreign.py table`; its byte layout is fillkit's
  docstring, format 2: a patch of another build's format is refused by name, and so is an op kind the patcher doesn't
  know, never skipped; the page shows the format it reads) is in the ROM, so the patcher needs nothing beside the ROMs and the `.bps`: it finds the table by its
  magic in an uncompressed file. The holes' places are known only after linking: the build writes them into the built
  ROM's table (`tools/foreign.py fixup`) before the `.bps` is made. The marks come last, a word a piece at an 8-byte
  boundary: the patcher writes `0x57544600` plus its id once the piece is filled and checked.
- The game: `ModForeign_Has(MOD_FOREIGN_<NAME>)` (`src/mod_foreign.h`). The fill's dispatcher row (`onSceneEnter`,
  Play_Init before the scene's file is read) reads the marks as the first scene is entered (the title screen's), or at
  the first ask before it. `ModForeign_Usable(id)` is `Has` and the scene or object the piece is for missing none of
  its other pieces (`ModForeign_Absent` is any-of: one hollow line of a target makes it absent); a table asks it with
  a `MOD_FLAG_FOREIGN` flag (`{ MOD_FLAG_FOREIGN, MOD_FOREIGN_<NAME> }`, a place line's or a talk's condition), and a
  person who can't do what he'd do without a piece says so with the kit's notice, `MOD_FOREIGN_TEXT_NEEDS_OOT`. Every use of a piece's header sits in a
  function that asks it first (`tools/check_foreign.py`, which reads the mod's C, its headers and its tables: a
  `.def`'s line is file scope wherever it's included, so a piece's place named in one, a wear's look, is refused as a
  header's is); a quest step that needs a piece asks before setting any flag or taking any item, so a game without the
  piece says so at the step's start and never soft-locks. The kit refuses an absent piece: `ModObject_Request` and
  `_RequestEx` give `OBJECT_SLOT_NONE` for its object, `ModObjStream_Start` and `_StartIfRoom` never stream it (false,
  `noRoom` `MODOBJSTREAM_NO_PIECE`: a `ModLook`'s look and the wear kit's never come, so nothing draws the hole's
  zeros), `ModScene_Go` refuses its scene, and the row turns a scene he is about to enter anyway (a save, a song, the game's
  own exit) into `MOD_FOREIGN_WAY_OUT`'s before its file is read (`ModScene_EnterInstead`), so a hollow scene is never
  loaded.
- The build (`scripts/build.sh`): the other games' ROMs found in `rom/` (up to three ROMs there) or named by
  `MOD_OOT_ROM` and `MOD_SM64_ROM`; with them, the programs verified before compiling, the built ROM filled as the
  patcher fills it into `decomp/build/n64-us/mm-mod-filled.z64` (never `out/`) with its record beside it, each filled
  piece's display lists walked (the segment audit), the player's path from scratch checked to give that same ROM, and
  every file to be published scanned for a run of a filled piece (`tools/foreign.py leakscan`: stride 1 against every
  32-byte window of the piece with 8 byte values or more; and the repo's tracked text files' literals read as bytes,
  the integers as u8, s16, u32 and u64 in both orders, a unary minus as its two's complement and a C suffix allowed,
  and the strings' bytes and escapes; `leakscan --selftest`, a check.sh line, plants a made-up piece each of those
  ways). The ROM the patch is made from is checked to have every hole zeros. The play test plays the filled ROM when there is one, its sha1 checked
  against the build's record.
- The holes are uncompressed, so the ROM grows by their size: `tools/mod_memory.py` prints the ROM's room (its size,
  the pieces' total and what's free under 64 MiB), and check_foreign checks it with a built ROM.
- The patcher (`tools/fillkit.py`; the build copies it into `out/patcher/` as `mm-mod-patcher.py`, with its page
  `mm-mod-patcher.html`, `Patch-Windows.bat` and `HOW-TO-PATCH.txt`, from `tools/templates/patcher/`, and a copy of the
  `.bps`: the folder a player puts the ROMs in). Its front doors:
  a folder holding the `.bps` and the three ROMs under any names (`python3 mm-mod-patcher.py [FOLDER]`, the `.bat`
  double-clicked), the files named (`--mm --bps --oot --sm64 [--out]`), the page (the same text run in the browser
  under Pyodide: the files are read there and the game saved from there, nothing sent anywhere), `--rom ROM --fill-only
  [--partial]` (the build's: a ROM of the mod's already patched), `--info` and `--identify`. It tells each file by the
  sha1 of its `.z64` form (any byte order, or a `.zip`'s one ROM), else by its header's game, region and revision, and
  says what a file is that isn't the one it needs. Each source is gated by its decompressed sha1, or by every range's
  the ops read (another revision passes when the bytes the mod reads are the same), each piece by its own sha1 before
  anything is written; then its mark, then the header's CIC-6105 checksum again. A ROM already filled is checked and
  left as it is, so running it twice gives the same file. Without `--partial` every game a hollow piece needs must be
  given: the player's patcher never makes half a game by itself. It prints names, counts, offsets and hashes, never a
  byte. It also writes the item pool's choice (`--pool-off`, the page's tick boxes after "Make the game"; `--pool`
  lists the entries): [The item registry](#the-item-registry), "The item pool".
- CI (docs/github-build.md, "The secrets"): `OOT_ROM_URL` and `SM64_ROM_URL` are optional secrets beside `ROM_URL`;
  `tools/download_rom.py --kind oot|sm64 --optional` fetches each to the runner's temporary folder (never the
  checkout) and keeps only the exact dump the programs were read from. Without one, the build, the patch and the play
  test stay green and the same, and the run's "OoT and Mario 64 parts" job goes red saying which ROM it lacked. Every
  file the run uploads but the play test's opt-in pictures is scanned for a run of a filled piece first: a hit in the
  patch's files fails the build before its upload, one in the play test's withholds them and their summary (the patch
  was scanned and uploaded already). A link is never printed (`tools/test_download_rom.py`).
- The play test: the normal route's first step after its start (`START`), "The ROM's OoT and Mario 64 parts", checks
  the game found the pieces the ROM it plays marks filled (`gModForeignPresent`, `gModForeignLoaded`) against its fill
  table. A step that needs a
  game's pieces is `Step(..., needs=("oot",))`, and one for a ROM without them `Step(..., without=("oot",))`: on a ROM
  that hasn't (or has) them filled it's a named skip saying which secret or ROM was missing, never a failure. The
  trial build's proof piece (`tools/kit.py trial`: a prop `Obj_Trial_Oot` made with `new-actor --foreign
  oot_toki_objects --root SWORD_DL`, the Master Sword, placed in the Trial Field) is played three ways: its object
  loaded and its bytes in RDRAM hashing to the piece's sha1, from past 32 MiB (the trial puts a file of zeros,
  `mod_trial_pad`, `tools/mod_memory.py`'s `TRIAL_ROM_PAD` bytes, before the mod's scenes and objects, so its ROM is 40
  MiB as the game's will be once its pieces grow; the step fails if the hole isn't past 32 MiB); its display lists
  walked as the RSP reads them
  (romio's F3DEX2 walker on the RDRAM bytes, segment 6 at its slot, the segments its drawing actor sets counted, a
  pointer anywhere else judged against the live `gSegments`); and, on the hollow ROM (`--rom` the build's
  `mm-n64-us-compressed.z64`), its object refused a slot and its prop never there, nothing crashing.
- A piece cut from a bigger object, to stream less: `oot_master_sword` is the sword's list alone of
  `OBJECT_TOKI_OBJECTS` (`oot_toki_objects` without the Door of Time, a few KB), the look on Link streamed while it's
  worn; the pedestal's actor draws the whole `oot_toki_objects` it stands in.
- An actor that draws a piece: `tools/kit.py new-actor <Name> --kind prop --foreign PIECE [--root ROOT]` (an object
  piece): its profile names the piece's object, its Draw asks `ModForeign_Has` first, sets the segments the piece's
  program maps for its drawing actor (8 and 9 for `oot_toki_objects`, to `gEmptyDL`) and draws `ROOT` (a display list
  of its program's roots: the first one without `--root`) through `MOD_FOREIGN_ADDR(6, ...)`. Adding a piece is
  adding-things.md, "A piece from another game".

## The ROM layout and the text table

**The rules.** The mod's own lists live in mod-owned files that `scripts/setup.sh` copies in and the vanilla files
include, never in the patch: text in `assets/text/mod_message_data.h`; in the ROM layout, modules in
`spec/mod_code.inc`, songs in `spec/mod_sequences.inc` (their `DEFINE_SEQUENCE` lines in `src/mod_sequence_table.h`,
which the game's sequence table includes at its end), the actor overlays in `spec/mod_overlays.inc` (written by
`tools/gen_spec_overlays.py` from the actor table: re-run it after adding an actor), the data files in
`spec/mod_static.inc` and the mod's own scenes' files in `spec/mod_scenes.inc` (written by `tools/gen_scenes.py`). Only
the actor table's slots are still in the patch. Data the game reads a piece at a time lives in `src/static/`: never
loaded whole, never compressed, and its symbols are used only for their addresses (a DMA of a piece). check.sh fails
when the ROM layout misses a module, overlay, data file, song, object or scene's file.

The mod's entries in two vanilla lists are kept in mod-owned files, so adding a module, an actor overlay, a song or a
message doesn't change the patch (each patch change makes setup reset the vanilla files). The patch only adds an
`#include` of each to the vanilla file, and `scripts/setup.sh` copies the mod's `spec/` into the decomp's `spec/`
(the text file comes with `assets/`).

| Mod file | Included by | Holds |
| --- | --- | --- |
| `spec/mod_code.inc` | `spec/spec`, in the code segment after `z_actor.o` | The `z_mod_*.o` modules, in link order |
| `spec/mod_sequences.inc` | `spec/spec`, at the end of the `Audioseq` segment | The mod's songs, in the order of the sequence table |
| `spec/mod_overlays.inc` | `spec/spec`, at its very end | One segment per mod actor, each `after` the one before |
| `spec/mod_static.inc` | `spec/spec`, after `spec/mod_overlays.inc` | The mod's data files (`src/static/`), in the ROM only |
| `spec/mod_scenes.inc` | `spec/spec`, after `spec/mod_static.inc` | The mod's own scenes' files and their rooms' (`src/scenes/`, written by `tools/gen_scenes.py`) |
| `spec/mod_objects.inc` | `spec/spec`, after `spec/mod_scenes.inc` | The mod's own objects' files, at segment 6 (`src/objects/`, written by `tools/import_model.py --spec` from `src/mod_objects.def`) |
| `src/mod_object_table.h` | `include/tables/object_table.h`, at its end | The mod's own objects (`src/mod_objects.def`) in the game's object table, after its own |
| `assets/text/mod_message_data.h` | `assets/text/message_data.h`, before its last two messages | The mod's messages (0x3Exx) |
| `spec/mod_soundfonts.inc`, `spec/mod_samplebanks.inc` | `spec/spec`, at the end of the `Audiobank` and `Audiotable` segments | The mod's own soundfont and its samples' bank, when it has instruments (written by `tools/gen_soundfont.py`) |
| `assets/audio/sequences/mod_seq0_fonts.inc`, `mod_sfx.inc` | sequence 0 (`seq_0.prg.seq`), at its top and its end | Its include of the mod's soundfont (first in its list), and the mod's sound effects' channels (`tools/gen_soundfont.py`, `tools/gen_sfx.py`) |
| `src/mod_sfx_bank.h` (with `src/mod_sfx.def`) | each of six sound effect bank tables (`include/tables/sfx/`), at its end | The mod's sound effects of that bank, after the game's |

`spec/mod_overlays.inc` is written by `tools/gen_spec_overlays.py` from the actor table: every `DEFINE_ACTOR` line
marked `// Mod` gets a segment in slot order, from the C files in its `src/overlays/actors/ovl_<Name>/`, the first
`after` the last vanilla actor overlay in the spec and each next one after the one before, so two overlays can never
share a VRAM address. `scripts/check.sh` checks it's up to date, and that the spec, preprocessed as the build does,
includes every C file in `src/code/`, `src/overlays/`, `src/static/`, `src/scenes/` and `src/objects/`, every song in
`assets/audio/sequences/`, and the mod's soundfont and samples' bank (`assets/audio/soundfonts/`, `samplebanks/`).

**Data files** (`spec/mod_static.inc`, from `src/static/`) are segments the game never loads whole, like its own
`item_name_static`: no segment number, no `compress`. The code reads a piece of one into a buffer with
`DmaMgr_RequestSync(dest, SEGMENT_ROM_START(file) + offset, size)`, where the offset is a symbol's address less the
segment's (`SEGMENT_START(file)`): the link lays the segment out in the ROM exactly as at its addresses (a test link
with the decomp's `mkldscript` showed every texture's bytes at that place). Only an uncompressed file can be read a
piece at a time (`DmaMgr_ProcessRequest` crashes on a part of a compressed one), so check.sh fails on a `compress`
there. The symbols are linked at addresses nothing is loaded at: never draw from one or read it, only take its
address. Today there are four: `mod_item_static` (the pouch items' icons and names), `mod_quest_static` (the quest
log's notice), `mod_title_static` (every title card of the mod's overlays, read by the boss kit into its copy as it's
shown) and `mod_hint_static` (every HUD hint, read by the HUD into its cache: "The HUD's hints" below). A card or a
hint is written by its generator with texkit's `rom_textures()` into a file of its own (`<actor>_hud.inc.c`, a
`--hud` mode), global in the ROM file that defines `MOD_TITLE_STATIC` or `MOD_HINT_STATIC` and an extern declaration
in the actor, which only takes its address. The decomp's
Makefile rebuilds the spec when any `spec/*.inc` changes, but it doesn't know `message_data.h` includes the mod's text,
so `scripts/build.sh` removes the encoded text before every build.

The actor table's slots are still in the patch. The songs' `DEFINE_SEQUENCE` lines are the mod's own,
`src/mod_sequence_table.h`, which the game's sequence table includes at its end by its path from there
(`../../src/`: the sequences' own preprocessing has no `src/` on its include path); the decomp's Makefile doesn't know
of the include, so `scripts/build.sh` removes the files built from the table (the sequence order and
`sequence_table.o`) before every build.

The Makefile knows nothing of the headers a C file includes, either (IDO writes no dependency files): a vanilla header
edited, or a file of the mod's a vanilla file includes, would leave the old object in the ROM. So `scripts/build.sh`
first runs `tools/stale_objects.py`, which reads what every C file includes, compares each header with what it held at
the last build (`mod_headers.json` in the build's folder) and removes the objects a changed one leaves stale.

## The lifecycle dispatcher

**The rules.**

- The game calls the mod's modules only through the lifecycle dispatcher: a new module registers a row in its
  `sModules` table (its `MODHOOK_AT` entries in the points' order, the music arbiter's row last), never a new vanilla
  hook; `scripts/check.sh` fails when a module has no row.
- World work that must hold still in stopped time goes in a row's `frameWorld`.
- Something handed to the next scene goes through the mailbox (`ModScene_Carry`, `_CarryValue`, `_Arrived`, `_Done`,
  `src/mod_scene.h`), never a flag read every frame.
- A scene change of the mod's is `ModScene_Go` (`ModScene_Redirect` or `_RedirectStart` for one the game started),
  never `nextEntrance` and `transitionTrigger` by hand; where a spawn is, `ModScene_SpawnPos`. A scene about to be
  entered is turned into another only by `ModScene_EnterInstead`, from an `onSceneEnter` row only.
- A round trip to another scene and back to Link's own spot (a flashback) is `ModPlace_MarkReturn` before the
  `ModScene_Go` and `ModPlace_GoReturn` to come back, the two joined by a mailbox bit
  ([Places: the scene additions table](#places-the-scene-additions-table): its round trip).
- `onDied` gives the same result done once or many times; `drawHud` never calls into Player (nor asks
  `MOD_LINK_CUTSCENE_CAN_START`, which does).

The game calls the mod's modules (`src/code/z_mod_*.c`) at a few fixed points, and each of those points calls one
function of `src/code/z_mod_hooks.c` (`src/mod_hooks.h`). That goes down one table, `sModules`: a row per module, run
in table order. A row is its `MOD_MODULE("name")` line (its file, `src/code/z_mod_<name>.c`, which check.sh and
`tools/kit.py` read and the build leaves out), then an entry for each point it has, `MODHOOK_AT(point, function)`, in the
points' order (`ModHookPoint`, `mod_hooks.h`); a point it doesn't have it leaves out. Only an entry takes room in the code
segment (8 bytes: the point and the function), and the host compiler's check has each function's type the point's
(`MODHOOK_AT`'s test, under `CC_CHECK`). A new module adds a row; it never adds a call to a vanilla file.
`scripts/check.sh` fails when a module in `src/code/` has no row, when the music arbiter's row isn't the last, and when a
row's points are out of order, twice, or not the header's (`kit.py list modules`: `ModHooks_Frame` runs a row's
`onSceneSettled`, `frameInput` and `onDied` as its entries come).

| Point | Called from | For |
| --- | --- | --- |
| `onSceneStart` | `Actor_InitContext`, before the scene's actors are spawned | Forgetting the old scene's actors, what lasts one visit |
| `onSceneEnter` | `Play_Init`, before the scene's file is read (no `PlayState` yet; nothing of the scene's exists) | Turning the scene about to be entered into another's, with `ModScene_EnterInstead` only (`tools/check_kit_calls.py`): the fill's row only, a scene of another game's that this ROM hasn't got turned into `MOD_FOREIGN_WAY_OUT`'s |
| `onSceneSettled` | The frame, the first one of the scene with no transition on (`transitionTrigger`, `transitionMode`), just before the module's `frameInput` | Taking what the scene before handed over: the old scene keeps updating through its fade-out, and must not take it |
| `onCycleReset` | `Sram_SaveEndOfCycle` (Song of Time), `Sram_ResetSaveFromMoonCrash` | The mod's RAM state for the cycle |
| `onFileLoad` | `Sram_OpenSave`, before the file is read, after every `onCycleReset` (a loaded file starts a cycle too) | Per-file RAM state |
| `onMoonCrashBefore`, `onMoonCrashAfter` | `Sram_ResetSaveFromMoonCrash`: before the file is read back in (then every `onCycleReset`), and after | Keeping what has to outlive the reload (the save-flag registry's keep+crash bits, `z_mod_flags.c`: the story's seen bits) |
| `onSaveRead` | `Sram_OpenSave` once the file is read in (a normal or an owl save), and `ModHooks_OnMoonCrashAfter` once a moon crash has read it back: the only two ways a save gets into RAM | Bringing an older file up to date before anything reads it (`z_mod_save.c`'s versions, then the item registry's pouch, `ModItem_OnSaveRead`) |
| `onRoomActors` | `Actor_SpawnSetupActors`, first thing in every frame's actor update, when a pass over a room's own actors is due: a room has loaded (`prevHalfDay` 0; a room with no actor list too, which the game makes no pass for, told by its segment and number), or a dawn or dusk has come while Link is in it; even in stopped time | Changing the room's list in its RAM copy before the game reads it, and spawning what's added with it: places (below) |
| `frameInput` | `Player_Update` (`Player_UpdateModPre`), before Player reads its input; even in stopped time | Every frame, what Link does: claims on buttons, toggles, his powers; the boss kit letting him go from a frozen grabber; a boss's camera for play lending the game's main camera back for Link's own view (the C-Up look, the bow, the hookshot, the Pictograph Box: `ModBossCam_FrameInput`) |
| `onDied` | The frame, just after the module's `frameInput`, every frame from `GAMEOVER_DEATH_START` to before `GAMEOVER_REVIVE_START` (a game over, not a fairy's revival) | What dying costs. Called each frame, so it has to be the same done once or many times |
| `frameWorld` | The frame, after every module's `frameInput` and `onDied`; skipped while `ModBoss_TimeStopped()` | What the world does around Link: fires, quakes, timers, spawns |
| `post` | `Player_Update`, after Player's own update | The end of the frame's claims; a boss fight whose boss is gone without ending it is ended; the boss kit's continue choice; what Link holds or set off, kept as his (the developer kit) |
| `telescope` | Player's telescope update (`func_8083A98C`), which replaces `Player_Update` | What has to go on while Link looks through one |
| `drawHud` | `Interface_Draw`, after Link's hearts | The mod's HUD |
| `onOcarina` | `Message_DrawMain`'s `MSGMODE_OCARINA_PLAYING`, every frame Link plays the ocarina, before the game looks for a song of its own (as the message system draws: in stopped time too); true takes the notes, skipping the game's look that frame and the rows after | Songs of the mod's own (the `song` row only) |
| `onHit` | `CollisionCheck_ApplyDamage` (`ModHooks_Hit`), as a blow that got past the game's own tests (its AT collider's actor and atFlags, and its element's dmgFlags, on one of an actor's AC colliders) is about to go into the actor's `colChkInfo.damage`, which the game's actors take off their `colChkInfo.health`; every row in turn gives what it does; in stopped time too | The developer kit's one hit kills (the `dev` row only, below) |
| `onOptions` | `func_801457CC`, the file select's start, once the flash's options page is read in (`ModHooks_OptionsRead`; NULL when it couldn't be read), and `Sram_WriteSaveOptionsToBuffer`, as its Options page closes and the page is about to be written (`ModHooks_OptionsWrite`) | The mod's own options in that page past the game's `SaveOptions`, for every file (the `dev` row only: its tools) |
| `optionsMenu`, `optionsDraw` | The file select's Options page (a game state of its own: no `PlayState`): `FileSelect_UpdateOptionsMenu` after B and before the game's stick and A (`ModHooks_OptionsMenu`, true when a row took the frame's input), and last in `FileSelect_DrawOptionsImpl`, the page's matrix loaded (`ModHooks_OptionsDraw`, with the file select's font and the page's alpha) | A row of the mod's with the game's Sound and Z-Targeting, above the page's window (the `dev` row only) |
| `onNewFile` | `Sram_InitSave`, a new file made at the file select, after the game's own new save is set up and before its name is written in | What a file of the mod's starts with (the `story` row only: the debug save's items, the first cycle, the testing masks) |
| `onFirstCycle` | `Sram_OpenSave`, a first-cycle file opened, once the game has put its day, time and entrance (South Clock Town) in | Where it starts (the `story` row only: the prologue in Majora's Lair) |
| `onEntrySpawned` | `Actor_SpawnEntry`, each of a room's (or scene's) actor list's entries just spawned (`ModHooks_EntrySpawned`; nothing when it didn't), and `ModPlace_Add`, a place line's added actor just spawned (an entry made of its line: its id, place and params, its rot 0) | What the entry's actor is to be like, known by its origin (`ModActor_EntryOrigin`, "NPC kills"): one killed earlier this cycle comes back dead (`npc_kills`), one squashed flat comes back flat (`squash`) |
| `onLinkHurt` | `func_808339D4` (Player's damage), after the Giant's Mask's quartering, as Link's health is about to change by a blow; in stopped time too | What the blow changes it by, each row given the one before's: the companion's guard halves it, then the fire power's fire hearts soak it up (the rows' order) |
| `drawMoon` | `EnFall_Moon_Draw`, the moon's model just drawn, its matrix current; every frame it's drawn, in stopped time and through a telescope too | What the mod draws on the moon, in its model space (the `bodhi` row only: the scar a blast leaves) |
| `onTalk` | `Player_ActionHandler_Talk`, as Link takes a person's offer on A (`ModHooks_TalkStart`: whom Player talks to), only when `ModVoice_MayTake` lets it (Link's own A on the person's own offer, nothing of the game's depending on it) | A row claims the person by filling a `ModSay` (its box and how, or a voices table); the first claim's voice is spawned and Player talks to it (the squash's row, then the `item` row's reactions, then the `voice` row's tables: see [A game person's talk](#a-game-persons-talk)) |
| `onGameSong` | `Message_Update`'s `MSGMODE_18`, a song of the game's played in free play, before the game acts on it (`ModHooks_GameSong`); in stopped time too | Whether the game's song is the game's (`MODHOOK_SONG_OWN`), taken (`_TAKEN`: its line's note, warp or module after) or refused (`_REFUSED`, or a text of the mod's in the game's restricted-song box) (the `song` row only: `src/mod_game_songs.def`) |
| `drawLink` | `Player_DrawImpl`, before Link's skeleton is drawn (`ModHooks_DrawLink`, only for the player Link is); every frame he's drawn (twice with his reflection), in stopped time too | Asking what he wears (`ModWear_On`): a row asks and draws nothing, the wear kit drawing it all after his skeleton (see [Things on Link's limbs](#things-on-links-limbs)): the `blade` row's blade in his hand, the `dev` row's head marker |
| `drawActor` | `Actor_Draw`, every actor drawn, every frame (in stopped time and through a telescope too): just before its own draw (`ModHooks_ActorDraw`, `done` false: its matrix and colour filter set) and just after it (`ModHooks_ActorDrawn`, `done` true: before the filter's end and its shadow) | How an actor is drawn, never something drawn of a row's own: another shape (`ModActor_ReshapeBegin` and `_End`) or colour (`ModActor_ColourBegin` and `_End`), the `squash` row's ("Squashed flat": the flat and the gilded), undone after |

The frame points only run for the player Link is (`GET_PLAYER`). `frameWorld` is a time stop's rule for work outside an
actor's update (see [boss-kit.md](boss-kit.md)), kept by the dispatcher: the burned town's fires and the march's far-off
steps are there. Two things still keep their own: the NPC kills' death fall checks the time stop itself (it runs before
the companion's frame, which ends a time stop, so in `frameWorld` it would fall a frame sooner as time starts again),
and a time stop's freeze runs in the companion's `frameInput`, after the blade, wear, NPC kills', squash and boss spawn
rows', so an actor that a later module spawns that frame escapes it for one frame. `drawHud` also runs while the game is
paused, when the Player overlay may be unloaded for the pause menu's: nothing in it may call into Player (Link's seat's
`ModLink_Seated`, for one; `ModLink_CanAct`'s `MOD_LINK_CUTSCENE_CAN_START`, for another).

`drawActor` is asked twice for every actor drawn, so `ModHooks_ActorDraw` and `_ActorDrawn` don't walk the whole table:
the first scene start finds the span of `sModules` its entries are in (the first, and one past the last), and they walk
only that (with no row, nothing). A row draws nothing of its own there: the actor's own draw comes next, with its
matrix and render mode, and whatever a row put on the display lists is undone in its `done` call.

Three points have no column. `ModHooks_PlayerInit`: `Player_Init` hands Player's driving action's two functions
(`Player_ModSetDriving`, `Player_ModIsDriving`) to Link's kit, which keeps them for the seat (`ModLink_Seat`,
`ModLink_Seated`, `src/mod_link.h`: overlays can't call Player's). `ModHooks_OnBonk`, Player's roll into a tree or a
Beaver Race ring (`func_80840A30`), and `ModHooks_OnBodies`, the game's collision pass finding two OC bodies overlap,
one of them the player type (`CollisionCheck_SetOCvsOC`, first, so bodies that don't push count too): both are Link's
contacts ("What Link lands on and bumps"), a ROLL and a STOMP or BUMP, for any actor to ask from its update that frame,
or, if a time stop had time stopped, the first frame the frozen actors update again (the `link_move` row's
`frameWorld`, counting only a frame whose frame before ran it too: a time stop's last frame freezes the actors once
more, `ModCompanion_FreezeWorld`'s `freezeTimer`, so they move a frame after time does). A frozen tree sets no collider,
so a roll in stopped time knocks it only if it met the trunk in the last moving frame (the play test's `MERA_TREE`).

**Handing something to the next scene.** The old scene goes on updating through its fade-out, so a flag set as
Link leaves and read every frame gets used up in the scene it was meant to leave behind (`arriveDriving` did, as did
the flyer's trip and the awakening). The mailbox in `src/mod_scene.h` keeps that from happening:
`ModScene_Carry(MOD_CARRY_X)` in the scene being left; it only arrives with the next scene's start (the `scene` row,
first in the table), so the old scene never sees `ModScene_Arrived(MOD_CARRY_X)`. The next scene takes it, usually
in an `onSceneSettled`, and calls `ModScene_Done`. Until then it stays, through further scene changes; a cycle reset
or a loaded file throws everything away. A carry can take a number with it (`ModScene_CarryValue(MOD_CARRY_X,
value)`, read in the next scene with `ModScene_ArrivedValue`: the flyer's trip's two, `MOD_CARRY_FLYER_TO_MOON`
and `_FROM_MOON`, have a slot each). The truck's arrival at the wheel and the flyer's trip use it (the trip's
waits in the new scene until Link is on his feet, `ModFlyer_Update`).

**Changing scene.** A scene change of the mod's is `ModScene_Go(play, entrance, transIn, transOut, musicFade)`: false,
changing nothing, while a transition is on already (try again next frame); otherwise the next entrance, both
transitions, no respawn data, and the main music faded over `musicFade` frames (`MODSCENE_KEEP_MUSIC` leaves it).
`ModScene_Redirect` is its second half, for a change the game has started already (a blue warp's). The warp songs and
the boss room's blue warp use them. A scene change the game has just begun (its trigger set, its entrance not yet
taken) is sent elsewhere with `ModScene_RedirectStart(play, entrance)`, keeping its transition and respawn: the moon
crash on a story file, brought back to South Clock Town as the story starts (`z_mod_story.c`). Where a spawn of the
scene being played is, is `ModScene_SpawnPos(play, spawn, &pos, &yaw)` (the yaw optional).

Order matters in a few places, noted on the table: in a frame, telekinesis claims its buttons before the fire power asks
whether L is free of it (the input arbiter, below, filters Player's input once, after every row); at a scene start, the
companion moves old saves' items into the pouch before telekinesis adds itself; and the music arbiter's row is last, at
a scene start and in a frame, so it looks at what every module wanted (below): `kit.py new-module` puts a new row above
it, and `scripts/check.sh` fails when it isn't the last.

## Whether Link can act

Everything that starts something (an item used, a vehicle got into, a power switched on, a chest opened) first asks
whether Link is free for it, and each asks something different: the gathering works while he swims or rides Epona,
the truck only comes to him on his feet in his own form, telekinesis switches itself off when anything takes him over.
So there's no one "free" test. `ModLink_CanAct(play, needs)` (`src/mod_link.h`, `src/code/z_mod_link.c`) tests only
the `MOD_LINK_*` needs it's given, each one a test on GET_PLAYER(play) or the mod's state:

| Need | Test |
| --- | --- |
| `MOD_LINK_NO_CUTSCENE` | Neither `Play_InCsMode` nor a `csAction` of Link's |
| `MOD_LINK_NOT_IN_CS_MODE` | Not `Player_InCsMode` (the disguise's input uses this one) |
| `MOD_LINK_NO_TEXT` | No text box |
| `MOD_LINK_NO_TEXT_BOX` | No text box, the scene's title card not counted as one (`MSGMODE_SCENE_TITLE_CARD_*`: the game lets Link act under it). For a body's moves, which must have him from a scene's first free frame (Mario's `MARIO_LINK_NEEDS`) |
| `MOD_LINK_NOT_TALKING`, `_NOT_CARRYING`, `_ALIVE`, `_NOT_SWIMMING`, `_NOT_EPONA`, `_HAS_CONTROLS` | `PLAYER_STATE1_TALKING`, `_CARRYING_ACTOR`, `_DEAD`, `_8000000`, `_800000`, `_20` (the game has his controls) clear |
| `MOD_LINK_ON_GROUND` | `BGCHECKFLAG_GROUND` |
| `MOD_LINK_NOT_DISGUISED` | No mask transformation |
| `MOD_LINK_HUMAN`, `_HUMAN_OR_FIERCE_DEITY` | His form |
| `MOD_LINK_A_FREE` | No owner that takes Link's controls over holds A (`ModInput_TakenOver`: telekinesis) |
| `MOD_LINK_NOT_DRIVING` | No vehicle has Link (`ModVehicle_Driving`, the vehicle kit's registry) |
| `MOD_LINK_NO_FIGHT` | `ModBoss_FightOn()` false |
| `MOD_LINK_CUTSCENE_CAN_START` | `ModBoss_CanStartCutscene` (this one calls into Player: not from a `drawHud`) |
| `MOD_LINK_TIME_MOVES` | a time stop isn't on |
| `MOD_LINK_NO_TRANSITION` | No scene change |
| `MOD_LINK_NOT_GRABBED` | Not held by something that grabbed him (`PLAYER_STATE2_80`) |
| `MOD_LINK_NO_MASK` | No mask of the game's on his face (`currentMask` is `PLAYER_MASK_NONE`): one mask at a time, the charm's and the body mask's need |

A feature names its set once where it's used more than once (`TRUCK_LINK_NEEDS`, `PSI_LINK_NEEDS`...). For bosses,
`ModBoss_PlayerSituation` (boss-kit.md) says what Link is doing, as bits, rather than whether he can do something.

**The rule.** Whether Link is free to do something is asked with `ModLink_CanAct(play, needs)`, passing only the
`MOD_LINK_*` needs the feature means, never a hand-written test of Player's flags; a test none of the needs makes
becomes a new need.

**Letting Link go of an actor.** An actor that's frozen, gone or no longer Link's to deal with lets go of him with
`ModLink_Forget(play, actor)`: his lock-on on it ended, a talk it offered, an item exchange and an ocarina interaction
with it dropped, so nothing of Player's goes on with it. `ModLink_DropLockOn(play)` drops his lock-on alone, whatever
it's on (Z-targeting cleared as Player clears it: for a power that takes his aim, telekinesis), and
`ModLink_RefuseTalk(play, actor)` only a talk the actor offered that he hasn't taken yet (an actor held still from this
frame, whose offer would otherwise still be good for one frame). Never Player's fields cleared by hand.

## Holds on Link

A hold keeps Link where he is in `PLAYER_CSACTION_MOD_HOLD`, an action of the mod's that plays nothing (whoever holds
him plays his animations, or leaves him standing), with the holder as his `csActor`. Taken through `ModHold`
(`src/mod_hold.h`, `src/code/z_mod_hold.c`), a hold has an owner and a kind:

| Call | What it does |
| --- | --- |
| `ModHold_Begin(play, by, kind)` | `by` holds Link, as a `MOD_HOLD_CUTSCENE` or a `MOD_HOLD_ANIMATION` (an attack's pose). False, with nothing changed, if someone else holds him through `ModHold`, or if Player won't take a cutscene action |
| `ModHold_End(play, by)` | Lets go, only if the hold is still `by`'s: Link still in the hold action with `by` as his `csActor`. Anything that took him since (a vanilla cutscene, another hold) is left alone. At the truck's wheel he never left his seat, so the hold just ends there |
| `ModHold_BeginWait(play, by, kind)` | The same, in the game's own `PLAYER_CSACTION_WAIT` (the vanilla cutscenes' hold): its update keeps a swimmer afloat and plays his waiting animations, which the mod's hold doesn't. `ModBossCam` takes it when its cutscene gate opened on Link in the water, or when its boss asks for it (`holdWait`: the second boss's) |
| `ModHold_Reserve(play)`, `ModHold_Release(play)` | A pending hold, from a press whose holder doesn't exist yet (the companion's item: its actor is spawned on the press, and its cutscene's hold begins on its first update, the same frame, unless no sub-camera is free, when it tries each frame after). False if Link is held already. While it's pending, the hold's dispatcher row (`frameInput`) takes his buttons and stick (`MODINPUT_OWNER_HOLD`) and stops his momentum (his speeds 0), so nothing of a run carries into the cutscene; the cutscene's `ModHold_Begin` takes it over, `ModHold_Release` drops it (the actor gone without one), and so does a scene change. The play test's shard step puts a reservation on while Link walks under a full stick (`mm.Game.reserve_hold`, as `ModHold_Reserve` leaves it: the press never shows it, its hold taken over in the same frame) and fails unless he stands still in it, then walks again once it's released (`route.reserved_hold`) |
| `ModHold_Kind(player)` | `MOD_HOLD_NONE`, `MOD_HOLD_PENDING` (reserved, Link not in the hold action yet), or the kind. A hold taken by hand (below) counts as a cutscene |
| `ModHold_Holds(play, by)` | Whether `by` holds Link through `ModHold` now (its own hold on: Link still in the hold action with `by` as his `csActor`). A holder that must know whether its hold is still its own (one handed to another actor, one a vanilla cutscene took) asks it, never Player's fields |
| `ModHold_Pass(play, from, to)` | `from`'s hold handed to `to` as it stands (its kind, Link's action), with nothing let go between: `to` the hold's owner and Link's `csActor`, so only `to`'s `ModHold_End` ends it from then on. False, nothing changed, unless `from` holds him (`ModHold_Holds`). The awakened Master Sword's watcher hands its hold to the Flash Chain this way, the frame it spawns it |
| `gModHold` | The hold taken through `ModHold_Begin` (its owner and his actor id, its kind, its cutscene action), written only by `z_mod_hold.c`: named so the play test reads it where the header has it (`LAYOUT`), never a file's statics |

A time stop asks the kind: a cutscene ends a time stop, an attack's pose doesn't (and its holder isn't frozen, so it
lets him go). Nor does the let-go of an attack's pose: `ModHold_End` of a `MOD_HOLD_ANIMATION` hold sets Player's
`csAction` to `END` for him to act on, and the frame after, Link isn't in the hold action any more but is still in a
cutscene action, which read alone would end a time stop. So `gModHold.letGo` marks that let-go, and
`ModHold_LetGoOfAttack(player)` answers true while it's marked and his `csAction` is still `END`; the companion counts
it as the attack's hold (`ModCompanion_HeldByAttack`), and the hold's `frameInput` row clears the mark once Player has
acted on it (his `csAction` past `END`), as does a new hold or a scene change. A holder that lets go the moment time
stops (the blade rest's put-down, `ObjBladeRest_Laying`) leaves a time stop on: the trial's `BLADE_LAY_WORLD` step
begins the time stop mid-put-down and fails unless time is still stopped two frames after the rest lets go. `ModBossCam`
holds with `MOD_HOLD_CUTSCENE` for its cutscene (a boss's, the shard's and the fire power's: `EnCompanion` and `EnMera`
run theirs on the kit's camera), and the fire power's fist and eruption with `MOD_HOLD_ANIMATION` (not in a boss fight,
as before). The truck's pickpocketing (`EnTruck_Steal`) holds him with `MOD_HOLD_CUTSCENE`, and a refused hold means no
steal (the play test's pickpocketing step reads the hold every frame of both steals: a cutscene's, the steal's own).
Still taken by hand: the boss kit's continue choice (with the enemies halted; it lets go with `ModHold_LetGo`).

**The rules.** Holding Link still goes through `ModHold_Begin(play, by, kind)` and `ModHold_End(play, by)`, which only
ever end the caller's own hold, and a hold changes owner only by `ModHold_Pass`; never `Player_SetCsAction(..., PLAYER_CSACTION_MOD_HOLD)` or its `END` by hand in new
code (`check_kit_calls.py`). A press whose holder comes later reserves the hold (`ModHold_Reserve`; `ModHold_Release`
if none takes it), never a flag of its own read in Player. What reasons about Link held asks `ModHold_Kind`, never who
holds him.

## Link's movement requests

A feature that moves Link on his own feet (a jump, a run he makes by himself, his speed held up or scaled, his fall
slowed or made harmless) asks the kit (`src/mod_link.h`, `src/code/z_mod_link_move.c`), never Player's fields or the
pad by hand. Requests are like input claims: asked every frame they're wanted (a jump once), one made before Player's
update (a `frameInput` row) moves him that frame, one from an actor's update (after Player's) the next, and they all
end with Player's frame. Of a jump, a run, a speed floor and a scale the newest asked is the one Player acts on; of a
fall's limit and scale the gentlest asked wins, so two features never undo each other. A jump and a speed floor act
only while Link's on his feet (standing, turning, walking or running) on the ground. Users: the mask disguise (its
jumps, its characters' run speeds, the Postman's wind-up, the Bunny Hood's glide and the Great Fairy's levitate), the
Giant's Mask (its falls) and the charm (its jump, bounce and harmless falls: `ModCharm_Moves`, which the
developer kit's Springs asks too, `MOD_DEV_SPRING`).

| Call | What it does |
| --- | --- |
| `ModLink_RequestJump(play, velocity)` | A jump up at `velocity` from where he stands (Player's own jump action and animation, no voice). False, nothing asked, unless he's on his feet on the ground |
| `ModLink_RequestJumpEx(play, &jump)` | The same with a `ModLinkJump`: `MODLINK_JUMP_HELD` (his speed up times `cut` the first frame A is up on Player's own copy of the pad as he rises), `_IN_AIR` (also from his jump: a bounce), `_TURN` (he leaves along `yaw` at `speed`) |
| `ModLink_JumpFor(play, heights)` | The velocity that rises `heights` of his own height at Player's gravity (his boots' `REG(68)`, which he takes before each move) and the game's movement scale `m` (each frame he moves his velocity times `m`, the frame rate's divisor halved: 1.5 at 20 frames a second, while gravity is taken whole): a rise of `h` is `g/2 + sqrt(g*g/4 + 2gh/m)` |
| `ModLink_JumpOnA(play, owner, &jump)` | A held-A jump: an idle claim of A by `owner` (`MODINPUT_IDLE_TAKES_ROLL`, the input arbiter) while he's in his own form on his feet with nothing at hand A would talk to, pick up or open, and on its press the jump with `HELD`. The lock-on's jump attack, the sidehop and the backflip stay Player's; Goron Link's curl and Deku Link's spin too (his own form only) |
| `ModLink_ForceRun(play, yaw)` | With the stick idle (pushed less than 8), Player reads it as pushed fully along `yaw` (turned into the camera-relative stick he reads); the stick still steers |
| `ModLink_SpeedFloor(play, speed)` | On the ground, his speed at least `speed`, along the way he faces (a kick off) |
| `ModLink_SpeedScale(play, scale)` | His walk's and run's target speed times `scale` (0 holds him on the spot), 1 when nobody asks |
| `ModLink_AirVelocity(play, v)` | In his jump, his speed up is `v` as his update begins (a hover, a rise), before his gravity |
| `ModLink_FallLimit(play, speed)` | In his jump he falls no faster than `speed` as his update begins (then his gravity: a glide) |
| `ModLink_FallScale(play, scale)` | His fall counts for `scale` of its height (0: no fall damage, no hard landing): the start Player reads written that much as far above him, begun again whenever Player begins it again himself |
| `ModLink_FallHeight(play)` | How far he's fallen since his fall began, whatever scale was asked |
| `ModLink_StompBounce(play, v)`, `ModLink_StompBounceOff(play, off, v)` | Off a body he comes down on this frame (a stomp that counts, below) he jumps again at `v`, never cut, never off a solid's top; or, asked after the stomp was seen, off `off` alone (the stomped actor deciding) |
| `ModLink_Drive(play, &drive)` | A body with physics of its own (Mario's moves, from a `frameInput`): a `ModLinkDrive` put on him as his update begins, after the dash's step and his fall's re-base. `MODLINK_DRIVE_GROUND` while he's on his feet on the ground (his speed, way and facing), `_AIR` while he's airborne off it (those, his speed up, gravity and fall's cap, `terminal` negative as `terminalVelocity` is; a `GROUND` drive takes his fall's speed off to the ground's -4 as it's put on, so the frame after he touches down isn't a full fall's drop that Player's wall test meets the floor with and stops him dead: SM64's landing moves on). The newest asked wins; a jump asked the same frame still starts; Player's collision, landing and actions stay his own |
| `ModLink_Drive` in the water and locked on | `MODLINK_DRIVE_WATER` while he swims (`MODLINK_MOVE_SWIMMING` as his last update ended, still in the water): all of it as given, gravity 0 while he swims. Locked on (`MODLINK_MOVE_LOCKED`: Player's lock-on stand and walk) the `GROUND` drive acts on him as on his feet, and a jump asked with it starts; without a `GROUND` drive the lock-on stays Player's (the disguise's and `JumpOnA`'s jumps wait for his feet as before) |
| `ModLink_DrivesGround(play)` | Whether this frame's drive is `GROUND`: Player's own slide on a slippery slope gives way to it (the patch's `Player_HandleSlopes` asks), and so do his lock-on actions (`Player_Action_2` and `_3`), his idle's fidgets (`Player_ChooseNextIdleAnim`: none of Link's tunic pats, foot taps or swings while a body stands driven) and his walk off a ledge (`func_8083827C`: straight into his fall, `Player_Action_25`, with no hop and voice of Link's and no hang from the edge; the body's moves fall) |
| `ModLink_Swimming(play)`, `ModLink_WaterDepth(play)` | In one of Player's free swim actions (`Player_UpdateModPost` marks them); his feet's depth under the water's surface (negative above it), `MODLINK_NO_WATER` over none |
| `ModLink_WallKind(play)` | The kind of the steep wall against him (with `MODLINK_MOVE_WALL`): `MODLINK_WALL_CLIMBABLE` (a ladder or vines, Player's own climb), `_NO_GRAB` (`WALL_FLAG_0`: no ledge of it to grab), or 0 |
| `ModLink_WallKindOf(play, poly, bgId)` | The same kind of any wall (one a line met: `ModBoss_WallMet`'s; Mario's ledge probe ahead asks it) |
| `ModLink_Touching(play, &top)` | What he touched (a dyna-poly wall's actor as his update ended, or a body he overlapped in the collision pass after it, one with `MOD_ACTOR_POLE` first), NULL none, and its top (a dyna-poly's highest point, a cylinder's top). Only compared and read for its trait and place: it can be gone |
| `ModLink_Settle(play)`, `ModLink_Settles(play)` | Asked by a body's moves on a frame they've let go and he could be theirs (Mario's let-go frames): if Player's in his lock-on's walk or his guard (`Player_Action_5` to `_9`, `_15`, `_16`, `_18`), the patch puts him into his stand (`func_80836988`; out of his guard as `Player_Action_18` ends it, the item held before it given back) as his update begins, and his lock-on's stand (`Player_Action_2`, `_3`) doesn't walk him again from the stick that frame (a Switch lock-on outlasts Z taken from him), so the moves have him the next frame. Asked every frame it's wanted; the patch asks `ModLink_Settles` |
| `ModLink_LockedOn(play)` | What he's locked on to (`MODLINK_MOVE_LOCKED`: Player's `focusActor`), NULL none. Only compared and read |
| `ModLink_Put(play, &pos, yaw)` | His feet put at `pos` facing `yaw`, still, as his next update begins (`ModBoss_MovePlayer`: no fall counted), asked every frame it's wanted: a hang's top, a pole. Applied before the drive, which reads where he was put |
| `ModLink_Motion(play, &speed, &velocityY)` | His speed and speed up as his last update ended (what a bounce, a ceiling or Player's own action left them): the drive's one read of Player |
| `ModLink_OnFeet(play)`, `ModLink_Airborne(play)` | What Player said of him as his last update ended: on his feet (his idle, turning, walking and running actions: what a jump or a transformation needs), or in his jump |
| `gModLinkMove` | The requests and that state, written only by `z_mod_link_move.c`: named so the play test reads it (`LAYOUT`); `jumpRise` is the rise of the last jump Player started |

A held jump of 3 heights rises 3 heights; a 1-frame tap of one cut at 0.5 rises about 1, 2 frames about 1.2
(`tools/test_link_moves.py` prints them). A jump that lands where it left never hurts: Player's fall starts where he
left the ground. Player's side is three kit queries (`tools/check_hooks.py`'s `QUERIES`): `ModLink_MoveStart` as his
update begins, after every row's `frameInput` and the input filter (a dash's step, the forced run put on his copy of the
pad, the speed floor on his speed, his fall's start re-based and scaled, the air's asks, a held rise cut, and the jump
returned for him to start), `ModLink_MoveScale` in his walk and run (`Player_Action_13`), and `ModLink_MoveEnd` after his
update and the `post` rows (whether he's on his feet or in his jump, what he landed on or bumped, a steep wall against
him with its yaw, `MODLINK_MOVE_WALL` and `wallYaw`, never a step's edge, his head on a ceiling, `_CEILING`, the ground
touched, `_LANDED`, a floor under him in any action, `_FLOOR`, his feet's depth in water, the wall's kind, what he
touched and what he's locked on to, and the frame's requests ended). Player's own post-update hunk
(`Player_UpdateModPost`) marks his free swim actions `MODLINK_MOVE_SWIMMING` and his lock-on stand and walk
(`Player_Action_2`, `_3`) `MODLINK_MOVE_LOCKED`, never `_ON_FEET`, so what waits for his feet still waits. A new kind
of request is a field of `ModLinkMove` and a call here, acted on in one of those three.

A feature that moves Link for an ability (a held jump, a bounce, a fall made harmless, a dash) asks the fight's rules
first, its ability line's (`ModBoss_Allows`, `ModBoss_TryUse` on a press: "The boss fight's rules"); the developer kit's
tools are exempt.

**The rule.** Link moved for a feature (a jump, a run of his own, his speed held up or scaled, his fall slowed or made
harmless, a bounce, a body's own physics) is the kit's movement requests (`ModLink_RequestJump`, `_RequestJumpEx`,
`_JumpOnA`, `_ForceRun`, `_SpeedFloor`, `_SpeedScale`, `_AirVelocity`, `_FallLimit`, `_FallScale`, `_StompBounce`,
`_Drive`, `_Put`), asked every frame they're
wanted, or a dash through the dash kit ("Link's dash"), never Player's fields or the pad by hand
(`check_kit_calls.py`'s rule "Link moved by hand": a write through a Player pointer to his place, his speeds or his fall
outside the kit pieces that put him somewhere).

## What Link lands on and bumps

Every feature that asks what Link came down on (a stomp), hit from below with his head (a bump) or rolled into reads
his contacts (`src/mod_link.h`), never his place against an actor's by hand.

- **Bodies.** The game's collision pass (`CollisionCheck_SetOCvsOC`, before the actors update) calls
  `ModHooks_OnBodies` for every overlap of two OC bodies one of which is the player type, bodies that don't push
  included (a point with no column, like `ModHooks_OnBonk`: "The lifecycle dispatcher"). Against Link's own cylinder,
  the other body's bottom and top (a cylinder's, a sphere's, a joint sphere's element) are read as its last update left
  them, and his collider's as his last update left it and the one before (kept at `MoveEnd`): a STOMP when he was in the
  air before his last update (or landed in it), going down, and his collider's bottom before it no lower than the
  body's top, give or take `max(4, |his speed up|)`; a BUMP when he's in the air going up and his collider's top before
  it no higher than the body's bottom, give or take the same. A body that rose into his feet is never a stomp; his
  collider's bottom, not his feet, is what comes down (his feet tucked). Any airborne action counts, the game's jump
  attack and backflip too. A body squashed flat is drawn lower than its collider stands: its top is where it's drawn
  (`ModSquash_Shape`'s height of its top above its feet, "Squashed flat"), so Link comes down on what he sees.
- **Solids.** A solid's top he lands on (his `floorBgId`'s actor) is a STOMP, and its underside he hits as he rises (the
  ceiling's bgId the game's own check just kept, `D_801ED8B4`) a BUMP, both `solid`, seen as his update ends. A thing
  lying flat on the floor that must be stomped (a blade laid down) is a solid (`mod_solids.def`): a body that low is
  landed past.
- **Rolls.** Player's roll into a tree (or a Beaver Race ring) is a ROLL (`ModHooks_OnBonk`; `ModLink_Bonked`).
- **Who never counts.** A boss (`ACTORCAT_BOSS`: the game's bosses and mini-bosses, the mod's), an actor with
  `MOD_ACTOR_NO_STOMP` (its row, or a fight's claim: "The actor traits table"), and what he rides, holds, drives or is
  in a cutscene with, while he is (Player keeps the last cutscene's `csActor` after it ends: a holder that let him go,
  the blade rest after its put-down, counts again).
- **The window.** One contact of each kind per actor (a body of several spheres touches once), up to
  `MODLINK_CONTACTS_MAX`, published as Player's update ends in a frame the actors move in, so each actor sees it once:
  one that updates after Player that frame, a solid (it updates before him) the next, and one frozen by a time stop the
  first frame it moves again (in stopped time the window is empty and what came waits; the World's last frame freezes
  the actors one more, so it's published the frame after `frameWorld` has run twice in a row). A scene start forgets
  it, and the first collision pass of a scene counts nothing (his body before isn't known).
- **The bounce.** `ModLink_StompBounce` jumps him off a body he came down on in this frame's collision pass, stopped
  time or not, never twice for one stomp, and the window it's published in says so (`ModLink_StompBounced`, so a
  bubble he came down on asks no second); `ModLink_StompBounceOff` from the stomped actor's update, after the window
  showed it, at his next update while he's still in the air.
- **The fall he landed from.** From its peak, the highest he's been since he left the ground, down to where he landed:
  a high jump that lands where it began fell its whole rise (Player's own fall counts from where he left). Player
  beginning his fall again in the air (a bounce, a glide's or a flight's every frame, a climb) begins its peak again.

| Call | What it does |
| --- | --- |
| `ModLink_Stomped(play, actor)`, `ModLink_Bumped(play, actor)` | Whether he came down on `actor` (bumped it) in the window |
| `ModLink_Contact(play, kinds, actor)` | The window's first contact of one of `kinds` (`MODLINK_CONTACT_*`) with `actor` (NULL: anything), or NULL: its `speedY` (a pound from a hop), its `solid`, its actor's `id`. Only ever compared: the actor can be gone |
| `ModLink_ContactCount(play)`, `ModLink_ContactAt(play, i)` | Every contact of the window, for a module that acts on the game's own actors (which never ask about themselves) |
| `ModLink_Landed(play)` | The whole (unscaled) height of the fall he landed from in the window, from its peak, -1 if he didn't land |
| `ModLink_StompBounced(play, actor)` | Whether he came down on `actor` (a body) in the window and `ModLink_StompBounce`'s bounce went off it (the charm's, Springs'): whatever else would bounce him off it asks no second |
| `ModLink_Bonked(play)` | What he rolled into, or NULL |
| `gModLinkContacts` | The window and what waits for it (the play test reads it; `dropped` counts contacts past the limit) |

An actor that wants stomps keeps an OC body of the player type (`OC2_TYPE_PLAYER` among its `ocFlags2`'s types, as the
templates' do); a frozen actor registers no colliders, so it isn't stomped while frozen.

## Link's dash

Link carried from where he is to a point, frame by frame, or put there at once (a blink), is the dash kit
(`src/kit/mod_link_dash.inc.c`, an overlay kit: each actor that dashes him includes it), never `ModLink_Dash` by hand
(`check_kit_calls.py`'s rule) nor his place written. `ModLinkDash_Try(play, by, &dash)` makes its checks
(`ModLinkDash_MayStand`) and then asks `ModLink_Dash` in the code segment, which carries him a part of the way as each
of Player's updates begins (`ModBoss_MovePlayer`: his fall begun again, his speed stopped):

- **The hold.** A dash over frames is its actor's own `MOD_HOLD_ANIMATION` hold's (`ModHold_Begin`; "Holds on Link"):
  `NOT_HELD` without it, `WAIT` while it's taken but not yet on him (in mid-air he lands first), and it stops where he
  is the frame the hold ends. A time stop goes on with it (an ANIMATION hold's holder keeps updating, and the dash is
  carried in his update), and a CUTSCENE hold would end a time stop, so a dash never takes one. A blink (frames 0) needs
  no hold (`MODLINK_DASH_ON_FOOT`): only that he's free (not on Epona, not in the game's cutscene mode, not grabbed),
  in mid-air and Z-targeting too.
- **The checks.** `ROOM` past `MODLINK_DASH_MAX` (800) or to an actor in another room; `WALL` (`ModBoss_WallBetween`
  chest to chest); `NO_GROUND` (`ModBoss_ProbeGround` and `ModBoss_IsSafeGround`: a void, an exit, deep water, lava, a
  slide, a climb, or a drop past 60 without `MODLINK_DASH_DROP_OK`); `NO_ROOM` (`ModBoss_RoomForBody` with
  `MODBOSS_BODY_GROUNDED`, so a scene of several rooms is no bar); `ARENA` (a fight's playable area,
  `ModBoss_PlayerMayStand`). Otherwise his feet go on the ground there (`MODLINK_DASH_KEEP_HEIGHT`: kept as high as the
  point asked, over lower ground). A `toward` actor dashes him `reach` short of it on his line to it, facing it, and
  asked each frame while `ModLink_Dashing` he follows it.
- **What it came to** is `gModLinkDash.result` (`MODLINK_DASH_*`: `DONE` when he's there), which the play test reads.

A feature that dashes him for an ability asks the fight's rules first. Which enemy a move that strikes one after
another goes to next is the chain kit's (`src/mod_link_chain.h`, the overlay kit `src/kit/mod_link_chain.inc.c`, its
state `ModLinkChain` the caller's own), never a search of the actor lists of the feature's own:

| Call | What it does |
| --- | --- |
| `ModLinkChain_Begin(play, &chain)` | A chain begun where Link stands: nothing struck, his Z target kept as it is now (read once: Player may drop it while he's held) |
| `ModLinkChain_Takes(play, &chain, actor)` | The cheap test (no rays): an enemy, alive, targetable now, with health, in his room, updating (`ModActor_Updates`), held by no feature (`ModActor_Holder`), within `MODLINK_CHAIN_LIFT` of its ground and `MODLINK_CHAIN_AREA` of where the chain began, not struck already; never a boss (`MOD_ACTOR_GAME_BOSS`, `_BOSS_REMAINS`, `_BOSS_SIZED`, the fight's boss) nor one a time stop can't hold (`MOD_ACTOR_TIME_STOP_EXEMPT`) |
| `ModLinkChain_Any(play, &chain, rays)` | Whether one Takes within `MODLINK_CHAIN_HOP` of him; with `rays`, whether a blink reaches one of the nearest `MODLINK_CHAIN_TESTS` |
| `ModLinkChain_Reaches(play, actor, &dash)` | A clear line from his chest to its focus (`ModBoss_LineSolid`), and its approach point (its body's radius plus `MODLINK_CHAIN_REACH` short of it, on its ground) where `ModLinkDash_MayStand` lets him stand; fills a blink there, facing it |
| `ModLinkChain_Next(play, &chain, &dash)` | The next link: his Z target first, then the nearest, the first a blink reaches (at most `MODLINK_CHAIN_TESTS` ray-tested a call, `later` set when more were left), marked done (struck, or passed over) so it's never asked again; `NULL` when none, or after `MODLINK_CHAIN_MAX` links |

A file that wants the rays `#define`s `MODLINK_CHAIN_RAYS` before the include, and one that wants `Next` (and the dash
kit's blink with it) `MODLINK_CHAIN_NEXT`: IDO keeps every static an overlay includes, called or not, so the readiness
(in the awakened Master Sword's watcher, loaded while it's drawn) compiles the rays and never the blink, and the chain's
own overlay everything. That's also why the finder isn't in the dash kit: the mask disguise includes it. Its first user
was an awakened blade's charged spin ([Enemy chains](#enemy-chains)).

The trial build plays all of it (`tools/playtest/route_parts/trial_moves.py`, Springs on): in the Trial Field a held
jump within a tenth of its `jumpRise`, a tapped one cut (at least half his height, at most two thirds of the held
one's), a held jump from a run outdoors (where A would roll), a drop from 500 that leaves him unhurt with `landed` past
400 and `fallDistance` never there, a stomp on the runner and its bounce, A by the song's teacher still talking (no
frame in the air), and a bump of the solids gallery's floating block from below (the stomp and the bump each tried
again, up to three times, only when a game frame went by unread: the window lasts a frame, and a frame read late is
never seen). Its dash pads
(`tools/kit.py trial`'s `TRIAL_DASH`, a prop whose Idle takes its hold and calls `ModLinkDash_Try`) carry him
`TRIAL_DASH_LENGTH` over `TRIAL_DASH_FRAMES` to `DONE`, and refuse a dash into the pond's deep water (`NO_GROUND`), each
hold let go. The charm's steps (`tools/playtest/route_parts/trial_charm.py`, Springs off) measure its
jumps and its drop with the same helpers (`moves_check_jumps`, `moves_check_drop`): the moves asked by the item.

## The boss kit and Link

The boss kit's part about Link is a module of its own (`src/mod_boss_link.h`, included by `mod_boss.h`, and
`src/code/z_mod_boss_link.c`; boss-kit.md lists its pieces). What it rests on in Player:

- **When a hold begins.** `Player_SetCsAction` only sets `csAction`; Player begins the hold from his next action that
  asks for it (`Player_ActionHandler_13`). In mid-air he lands first; held by something (`Player_Action_72`), hanging
  from a ledge, on a ladder, in a flower or rolled up, the action never asks, so the camera runs while he keeps his
  controls and the end stays pending. On Epona a hold crashes the game. So a cutscene on the boss's own time waits at
  `ModBossCsGate` for none of `MODBOSS_LINK_CANT_HOLD` for 3 frames in a row (not the frame he lands, or a
  knockback's last), and one the boss starts when Link walks up asks `ModBoss_ReadyLink` (`ModBoss_CanStartCutscene`
  and the ground), which replaced the ground test five callers wrote by hand. The hold has begun once Player has copied
  `csAction` into `prevCsAction` (`ModBoss_PlayerIsHeld`): only then does an animation played on him play out
  (`ModBoss_PlayerAct`), since the mod's hold plays nothing itself.
- **Freeing him.** `ModBoss_FreePlayer` asks the vehicle kit (`ModVehicle_Eject`, `src/mod_vehicle.h`) only while
  he's in a seat: a latch that only the vehicle that has him takes (`ModVehicle_TakeEject`, set otherwise it would
  throw him out the next time he got in), which puts him out its own way. Epona's dismount is
  `ENHORSE_FLAG_6`, which Player reads (with ground beside the horse, no cutscene and no talk) and the game never sets;
  the kit's row takes it back once he's off, or after 60 frames, since a horse left asking would throw him off every
  time he got on. A hookshot pull ends by moving the hook to his hand and taking it off what it holds (the arena's
  wall did that before; it now calls `ModBoss_EndHookshot`). Telekinesis has a public off (`ModPsi_ForceOff`), not the
  toggle.
- **Hits.** Player reads one knockback request a frame (`unk_B74`..`unk_B7C`, written by `func_800B8D10`, cleared at
  the end of his update), and only with no parent (Epona, a vehicle and a grabber are parents): `ModBoss_Strike` deals
  the damage alone there (`ModBoss_DamagePlayer`, through `play->damagePlayer`: the Giant's Mask, the companion's guard,
  the fire hearts), and keeps a stronger request made the same frame. Kinds 3 and 4 play through Player's
  invincibility, so the kit checks it first. A Goron or Deku guards all round behind a hard cylinder; the Mirror Shield
  is told by the shield in his hand. The disguise's Stone Guard holds the invincibility timer at -2 every frame it's up
  (it updates after Player), so an unblockable hit through it is spaced by the kit's own 20-frame count. Burning is
  Player's own `bodyIsBurning` with its flame timers, which he runs every frame (never for Deku or Zora Link, who die
  of it on land).
- **Grabs.** `play->grabPlayer` (Player's own rules) puts him in his held action, where he mashes free; the grabber
  sets itself as his parent. Nothing of the game's clears his parent when the grabber goes or freezes, and with a
  parent he can't move or take knockbacks. So `ModBossGrab_Release` is called from Destroy, and the kit's dispatcher
  row (`boss_link`, `frameInput`, which runs in stopped time) lets him go once his held state is gone while the boss
  that took him is still his parent: a boss frozen by a time stop or telekinesis can't see him struggle free. It only
  compares the boss's pointer with his parent, never reads it.

## The input arbiter

**The rules.** Buttons and the A and B labels go through the input arbiter: a feature that wants a button is an owner
with a priority in `sOwners` (`src/code/z_mod_input.c`) and calls `ModInput_Claim` each frame it wants it (or
`ModInput_Take` to hide it from Player only), reads presses with `ModInput_Pressed` and held buttons and the stick it
has with `ModInput_Held` and `ModInput_Stick`, never off `CONTROLLER1` (`check_kit_calls.py`), and never strips
Player's input or decides the A and B labels itself. The game's own use of a button asks `ModInput_GameMay`. An owner
that takes Link's controls over says so with its line's `MODINPUT_TAKES_OVER` flag, never a priority.

Every button the mod takes from Player, and every A or B label it shows, goes through `ModInput` (`src/mod_input.h`,
`src/code/z_mod_input.c`). Each feature is an owner, and `sOwners` gives each its priority (its own column, not the
enum's order). Claims last a frame: the `input` row clears them after Player's update (`post`) and at a scene start, so
a claim made from the code segment (a `frameInput`) takes effect the same frame and one made from an actor (they
update after Player) the next. `ModHooks_Frame` filters Player's copy of the pad once, after every row's `frameInput`.

| Call | What it does |
| --- | --- |
| `ModInput_Claim(buttons, owner, label)` | `owner` has `buttons` this frame: Player doesn't see them, and A or B among them shows `label` (`MODINPUT_NO_LABEL`: whatever it showed). False, with nothing changed, if an owner of a higher priority has one of them; the same priority takes them over (the later claim wins) |
| `ModInput_ShowLabel(button, owner, label)` | A label on A or B without taking the button, by the same priorities: the vehicles' and the cursor's B, whose owners take Player's input another way |
| `ModInput_Take(buttons, owner)` | Hidden from Player this frame, and nothing else: no claim, no label (driving, the shard's cutscene, telekinesis's turn-off press, B while a laid blade is on it) |
| `ModInput_TakeNow(buttons, owner)` | As `ModInput_Take`, and Player's already filtered copy of the pad stripped at once, for the rest of his update this frame: for a body made his by an item's press in the middle of Player's update (the body mask's, so no shield, roll or slash on its press's frame) |
| `ModInput_Free(buttons, owner)` | Whether a claim would be given now |
| `ModInput_Pressed(owner, button)` | A press on the raw pad (owners read it, not Player's stripped copy), unless another owner used it up |
| `ModInput_Consume(buttons, owner)` | Uses a press up for everyone else, Player included (nothing uses it yet) |
| `ModInput_Label(button)` | What Player shows on A or B (`Player_UpdateInterface`, ahead of the disguise's B label), or -1 |
| `MOD_DO_ACTION_*` (`mod_input.h`) | A label of the mod's own, from `MOD_DO_ACTION_FIRST` (0x40) past the game's `DO_ACTION_*`, given to `ModInput_Claim` or `_ShowLabel` as a game label is: `ModInput_LabelTex(doAction, tex)` spells it into the label's texture from the columns of the game's own labels' letters (Taunt: the T of Throw, the a of Attack, the u and n of Punch, the t of Quit), outlined as theirs are, through the patch's two hooks in `z_parameter.c` (the A label's load, the B label's set). A new one is a word whose letters the game's labels have, its columns a table in `z_mod_input.c` |
| `ModInput_Held(owner, button)` | Held down on the raw pad, read only by the owner that has it (below), unless another owner used it up: a held button (the fire's L, the colossus's Z, the vehicles' A and B) |
| `ModInput_Stick(owner, &x, &y)` | The stick as the game reads it (the pad's `rel.stick_x` and `_y`, -60 to 60 past the dead zone) while `owner` has `MODINPUT_STICK`; 0 and 0, and false, otherwise |
| `ModInput_StickDir(owner, &mag, &angle)` | The same stick as a push (0 to 60) and a way, as Player reads it (`Lib_GetControlStickData`: the way to add to the camera's yaw), while `owner` has `MODINPUT_STICK`; 0 and 0, and false, otherwise (a body steered by the stick: the colossus) |
| `ModInput_GameMay(button)` | Whether the game's own use of a button may go ahead (the minimap's L): false while any owner claims or takes it, this frame or the last finished one. A query of the game's code (`tools/check_hooks.py`'s `QUERIES`) |
| `ModInput_ClaimIdleEx(BTN_A, owner, label, takes)` | A weak claim of A, below every claim of it: Player keeps A, and shows `label` (leaving A to `owner`) only where his own A, as his last update left it, is one of `takes` (`MODINPUT_IDLE_TAKES_NONE`: nothing; `_ATTACK`; `_PUTAWAY`; `_ROLL`: nothing, or ATTACK while he isn't Z-targeting, the running roll outdoors, the caller passing `MODINPUT_IDLE_Z_TARGETING` when he is); talking, opening and climbing still win. Among idle claims the owners' priorities decide, the later of one priority having it; false when one above it has it |
| `ModInput_ClaimIdle(BTN_A, owner, label)` | `ModInput_ClaimIdleEx` taking A where it would roll, attack, put away or do nothing (a mask transformation's A ability) |
| `ModInput_IdlePressed(owner, BTN_A)` | A press of A that's `owner`'s idle claim's, never while another owner claims or takes A this frame, nor when the last finished frame's A was another owner's (its own claim of A the frame before doesn't count against it: Mario's air claim, so his A on the frame he lands, or again right after a jump): what an idle claim's owner acts on (the held jump, the Postman's wind-up), never `ModInput_Pressed` |
| `ModInput_IdleHops(BTN_A)` | Whether the idle claim of A takes his lock-on's hop (`MODINPUT_IDLE_TAKES_HOP`): Player's A-hop line asks it (`check_hooks.py`'s `QUERIES`), so A locked on is the claim's owner's (Mario's jump) and not Player's sidehop or backflip. `MODINPUT_IDLE_TAKES_DIVE` takes A where it would dive (Player's `DO_ACTION_DIVE`, on the water) |
| `ModInput_Remap(button, to, owner)` | Player's copy of the pad gets `to` wherever the raw pad has `button` held, pressed or let go, after the owners' strip, asked each frame like a claim (ended with the frame's claims; the newest asked): Mario's R as Player's Z, so the lock-on, its targets, Tatl and the camera stay Player's own. A button an owner has claimed or taken stays stripped as itself, and the remap is dropped for the frame while an owner above the asker has claimed either button |
| `ModInput_LabelFor(button, own)`, `ModInput_IdleOwner(BTN_A)` | Player's side of it: what he shows on A or B, `own` being his own label (a claim's, an idle claim's where it covers `own`, or `own`); who has the idle claim (while one has it he doesn't roll, put away or, not Z-targeting, hop on A). Queries of the game's code too |

"Has it" (`ModInput_Held`, `_Stick`): claimed by `owner` this frame, or in the last finished frame and by no one else
since, so an owner reads what it has whether it claims before or after it reads, from a `frameInput` row or from an
actor. The `input` row keeps the last finished frame's claims (who had each button, and what Player didn't see) as it
clears them, which is also what `ModInput_GameMay` answers from for a reader after the frame's claims have ended
(`Map_Update`; an actor asking `MOD_LINK_A_FREE`).

The stick is `MODINPUT_STICK`. The owners and their priorities are `sOwners`'s: `tools/kit.py list owners` lists them as
they are, from the table (the higher the priority, the more an owner takes from those under it; `(takes)` owners,
`DRIVING` and `HOLD`, only hide buttons from Player). The mask disguise (`DISGUISE`, 2) claims B with its ability's
label every frame Link is disguised (giving way to the label of an owner above it, as its B label always did), takes the
C buttons, claims D-Up while its actor is in play and D-Down while the revolver's character is on, and has A only by an
idle claim (the Postman's wind-up, "March"); a disguise carried in from the scene before takes B and the C buttons from
its init (spawned by its row, before the filter) while the character streams in. What's asked after the post row has
ended the frame's claims reads the last completed frame's (the arbiter keeps its owners until the next post): the
minimap's L (`Map_Update`) asks `ModInput_GameMay(BTN_L)`, whether any owner claims L, so telekinesis's claim and the
fire power's fire (which claims L every frame its power is Link's) keep it from toggling. A take doesn't count, since it
hides a button from Player only: at a wheel, as the colossus, in the journal or the developer kit's menu L toggles the
minimap as it always did. `MOD_LINK_A_FREE` asks `ModInput_TakenOver(BTN_A)`, whether an owner whose `sOwners` line says
`MODINPUT_TAKES_OVER` (telekinesis) holds A, for the actors' A prompts: a flag of the owner's, never a priority, so an
owner of a moment's own placed above the rest (a talk's prompt, a cutscene's skip) doesn't turn every A prompt off.
Every feature's held buttons and stick are the arbiter's (the colossus, the vehicles, the cursor, the fire, the
companion, the disguise, a cutscene's skip), and so is the talk kit's item prompt (`TALK_SHOW`); the one pad read
outside it is the developer tools' on the title screen's Options page, which has no play state.

A new button prompt: an owner in the enum and a line in `sOwners`, with a priority that says what it gives way to;
`ModInput_Claim` each frame it wants the button; `ModInput_Pressed` for the press.

## The music arbiter

**The rules.** A song that replaces the scene's music goes through the music arbiter: an owner with a priority and
flags in `sOwners` (`src/code/z_mod_music.c`) that calls `ModMusic_Want` from its module's `onSceneStart` and
`frameInput` (in a row above the `music` row, which stays last) while it should play, and `ModMusic_Play` for a cue of
its own; silence is `ModMusic_WantSilence`, a fade `ModMusic_FadeOut`, a fanfare `ModMusic_Fanfare`, a sound held on
while something lasts `ModSfx_PlayFor`. Never a song started or stopped on the main music by hand (the kit-only calls:
[Checking changes without a ROM](#checking-changes-without-a-rom)). A boss's theme is the kit's (`ModBoss_PlayTheme`),
an owner above the rest.

A song of the mod's that takes over the main music, in place of the scene's own, goes through `ModMusic`
(`src/mod_music.h`, `src/code/z_mod_music.c`). Each feature that wants the music is an owner, and `sOwners` gives each
its priority and what the arbiter does for it (its flags). A want lasts until the next look: the `music` row, last in
`sModules`, looks once at a scene start (`onSceneStart`, after every module has said what it wants for the new scene)
and once a frame (`frameInput`, after every row's; so, as the songs always did, in stopped time too, and
not while Link looks through a telescope). A cycle reset or a loaded file forgets every want.

| Call | What it does |
| --- | --- |
| `ModMusic_Want(owner, seqId)` | `owner` wants `seqId` as the main music, from a module's `onSceneStart` (the new scene's first music) and its `frameInput` every frame it should play. Of the owners that want it, the highest priority has it |
| `ModMusic_Play(owner, seqId)` | The owner's song starts now, on a cue of its own (the statue fading, the Giants' title): whoever wants the music, the next look decides who keeps it. A kept song starts at full volume and isn't looked at again for `MODMUSIC_KEEP_WAIT` (60) frames |
| `ModMusic_PlayFade(owner, seqId, fadeIn)` | The same, faded in over `fadeIn` frames (`ModMusic_Play` is it with 0) |
| `ModMusic_WantSilence(owner)` | `ModMusic_Want` of `NA_BGM_DISABLED`: the owner wants no music, and while it has it the main music is faded out (`MODMUSIC_SILENCE_FADE`, 20 frames), and no scene start forces a song |
| `ModMusic_FadeOut(seqId, frames)` | The main music faded out over `frames` if it's `seqId` (any, for `NA_BGM_DISABLED`), true when it was and is fading: what the kit's scene change, `ModBoss_StopMusic` and the Giants' theme once they've stopped use |
| `ModMusic_Fanfare(seqId)`, `_StopFanfare()` | A fanfare on the fanfare player, over the main music, and stopped |
| `ModSfx_PlayFor(sfxId, frames)` | A sound held on for `frames` frames (asked again to keep it going): the arbiter's `frameWorld` plays it each frame until its frames run out, then stops it, so it holds in stopped time and is stopped at every scene start, never left looping. `MODSFX_HELD` (4) at once |
| `MODMUSIC_OWNER_CUE` | A cutscene's cue no one wants after it (the prologue's two, the first boss's town, the Salesman's dance): played with `ModMusic_Play`, left to the scene. The arbiter's row for no one (`MODMUSIC_OWNER_NONE`), which no want can name: a row of its own would cost the code segment its loops over one more owner |

What a look does, by the owners' flags:

| Flag | At every frame's look | At a scene start's look |
| --- | --- | --- |
| `MODMUSIC_HOLD_TIME` | While it's wanted (even under a higher owner), `envCtx.timeSeqState` is held at `TIMESEQ_REQUEST`: no dawn or dusk change, no Final Hours | |
| `MODMUSIC_KEEP` | Once its wait is over, if it has the music and the main player has something else, and no scene change is on (a fade-out is left to fade), it's played again | Wanted at the last look and not now: it's stopped (or a boss's theme that would hand the music back to it), and `gSaveContext.seqId` cleared, so the new scene starts its own music even if it's the one the song drowned out |
| (any) | | The owner that has the music starts the scene with its song in place of the scene's (`gSaveContext.forcedSeqId`), unless it's playing already |
| `MODMUSIC_FROM_THE_TOP` | | ...and then even if it's playing already, from the top |
| `MODMUSIC_FADE_ON_RELEASE` | Wanted at the last look and not now, and still playing: faded out (`MODMUSIC_RELEASE_FADE`, 40 frames) | |

A boss's theme is an owner too, the highest: the boss kit's row wants it while one plays (`ModBoss_ThemePlaying`, from
`ModBossShow_FrameInput`), so no song here is put back over it, and the kit starts, ends and hands back the theme
itself (`ModBoss_PlayTheme`, `_EndTheme`, `_EndThemeSeq`, `_WinFanfare`, `_RestoreMusic`; its own
`TIMESEQ_REQUEST` hold, which a held song's hold only repeats). The owners, by priority, as the arbiter was built
(`tools/kit.py list music` lists them as they are now, from `sOwners`):

| Priority | Owner | Flags | What |
| --- | --- | --- | --- |
| 5 | `BOSS_THEME` | | A boss's theme, while it plays |
| 4 | `MARCH` | `FROM_THE_TOP`, `HOLD_TIME` | The Giants' theme in Termina Field once they've risen: the field starts with it on each visit, and their rising starts it on its cue (`HOLD_TIME` since the play test saw the evening's change at 17:10 fade it on the visit they rise in, which no scene start forced) |
| 3 | `MERA_DANCE` | `FADE_ON_RELEASE` | The Salesman's dance, while it plays (for Mera's rebuild) |
| 2 | `BEN` | `KEEP`, `HOLD_TIME` | The backwards Song of Healing, from the statue until Link leaves Termina Field or the moon falls |
| 1 | `BURNED_TOWN` | `HOLD_TIME` | Silence over a town burned by the first boss (for the story's rebuild) |

These keep what the songs did before the arbiter, frame for frame: the statue's song gave way only to a boss's theme,
and the march took the field from it (they never both want it: the statue doesn't start the song once the Giants walk,
and the song is over by the time Link comes back to the field from the moon). The kit-call lint
(`tools/check_kit_calls.py`) keeps the main music the arbiter's and the kit's: `SEQCMD_PLAY_SEQUENCE` on
`SEQ_PLAYER_BGM_MAIN` and `gSaveContext.forcedSeqId` fail anywhere else, with no site on its allow-list: the cutscenes'
cues (the Salesman's dance, `NA_BGM_KAMARO_DANCE`; the first boss's town, `NA_BGM_MINI_BOSS`, which never hands back;
the prologue's Majora's Wrath and its own song, faded in over 60 frames) are `MODMUSIC_OWNER_CUE`'s. Silences (a
cutscene stopping the music, the burned town's quiet) play nothing and stay outside it.

A new song that replaces the scene's music: an owner in the enum and a line in `sOwners`, with a priority that says
what it gives way to and the flags it needs; `ModMusic_Want` from its module's `onSceneStart` and `frameInput` (a row
above the arbiter's) while it should play, and `ModMusic_Play` for a cue of its own.

## Sound effects and the mod's soundfont

The game plays a sound effect by its id, `NA_SE_*` (`include/sfx.h`): its bank (the id's top bits: player, item,
environment, enemy, system, ocarina, voice), its index in the bank, and its parameters (`src/audio/sfx_params.c`:
importance, how it fades with distance, its random pitch, flags). The sound itself is sequence 0's
(`assets/audio/sequences/seq_0.prg.seq`, decomp source, not ROM data): it runs two to four channels per bank, and when
the game hands a channel an id (through its IO ports, `src/audio/sfx.c`) the channel looks the id up in its bank's
table and calls the channel script there, which sets its layers' instruments and notes. A bank's channels play the
bank's font's instruments: Soundfont_0's, the enemy bank's Soundfont_1's. A bank's table, its ids and its parameters
are all one list, `include/tables/sfx/<bank>bank_table.h`, which each reader includes with its own `DEFINE_SFX`.

**A sound effect of the mod's own** is a line of `src/mod_sfx.def`:
`DEFINE_MOD_SFX(bank, NA_SE_MOD_<NAME>, importance, distance, random, flags2, flags)`. Each table the mod adds to (the
player, item, environment, enemy, system and voice banks; not the ocarina's, whose sixteen are its notes) includes
`src/mod_sfx_bank.h` at its end through the patch (with `MOD_SFX_BANK`, its bank's number), which puts the def's lines
of that bank there as the table's own `DEFINE_SFX` lines: so the id is in sfx.h's enum after the game's (the bank's
next), its parameters in sfx_params.c, and its entry in sequence 0's table, `CHAN_NA_SE_MOD_<NAME>`. Its sound is
`tools/sfx/<name>.py`, a description on `seqkit.Sound`: layers (as many as the bank's channels clear when a sound
ends: two for voices, four for enemies, three for the rest), each an instrument of the bank's font (`instrument=N`, a
program number: `tools/kit.py font 0` or `font 1` lists each, read from the user's own extracted ROM, with its
samples, length, loop and the game's sounds that use it; without a ROM, the game's own sounds of the bank, read in
seq_0.prg.seq, show what each is), one of its effects (`effect=N`, a sample played as it was made, numbered by
`kit.py font`) or an instrument of the mod's own (`instrument="NAME"`), with notes,
rests, slides and repeats at sequence 0's 96 ticks a second. `tools/gen_sfx.py` writes them all as channels, layers and
envelopes into `assets/audio/sequences/mod_sfx.inc`, which sequence 0 includes at its end (one patch line). A channel
sets nothing on itself that the game's next sound on it would find (only its layers' instruments, envelopes and
transpositions), and its sound ends when its first layer does (the bank's channels watch layer 0), so the generator
puts the longest first. Played as any of the game's: `Actor_PlaySfx(&this->actor, NA_SE_MOD_X)`,
`Audio_PlaySfx(NA_SE_MOD_X)`, `Actor_PlaySfx_Flagged(..., NA_SE_MOD_X - SFX_FLAG)` every frame for one that lasts
while it's asked for.

*Blocks, and a line that plays another's sound.* A body that isn't Link's speaks for him through one offset: the age
row's `voiceSfxIdOffset` (the body line's `voice` column less `NA_SE_VO_LI_SWORD_N`) turns each of Player's voice calls,
Link's 32 slots from 0x6800 on, into the line as far past the body's first. So his voice is a **block**
(`tools/kit.py new-sfx-block <name> --bank voice --like NA_SE_VO_LI_SWORD_N --count 32 --map tools/sfx/<name>.py`):
32 lines in a row, `NA_SE_MOD_<NAME>` then `_01` to `_1F`, each with the parameters of the game's line it mirrors, and
one map, `tools/sfx/<name>.py` (its first line's sound file), whose `SLOTS` give each slot's sound (a name of its
`SOUNDS`, each a builder as a description's `sound(s)` is) or `None`, silent. A sound's first slot is its line
(`DEFINE_MOD_SFX`, its channel); every later slot of it is `DEFINE_MOD_SFX_AS(bank, id, as, ...)`, which puts the
line in its bank's table with another line's channel (`CHAN_<as>`), and a silent slot plays `MOD_SFX_SILENT`
(`CHAN_MOD_SFX_SILENT`, the gap's silent channel): so a block's 32 lines cost one channel for each sound of its map,
not one a line. `tools/check_sfx.py` holds a block to its map (its 32 lines in a row of its bank, each slot's macro and its `as` the map's, the slots the
game's lines from `LIKE` in order, every sound of `SOUNDS` some slot's, and a line of its family named for one of them,
`NA_SE_MOD_MARIO_UH` beside the block `NA_SE_MOD_MARIO_VOICE`, an alias of that sound's line) and every alias to a
line of its own bank with a sound of its own; `check_bodies.py` holds a body's `voice` to a block's first line. A sound
of another game's samples is `seqkit.foreign_said` (its sample whole, on its own note of its instrument), and a layer of
such an instrument playing any other note is refused as it's built.

*Another game's samples.* An instrument may be three samples of another game's (Mario's voice:
`tools/instruments/mario_voice_a.py` hoo, wah and yah, `_b.py` wah2, ooof and yahoo), key-ranged: `SAMPLES` (low,
normal, high: sample lines of `src/mod_foreign.def`, `tools/kit.py new-foreign --kind voice`) and `RANGES` (the low
one's last note and the high one's first; each sample sounds at its rate on its own note, those two and `BASE_NOTE`;
sfc's `RangeLo` is the note past the low one's last, its `RangeHi` the one before the high one's first, as
`AudioPlayback_GetInstrumentTunedSample` reads them). `gen_soundfont.py` writes each sample's placeholder itself
(`seqkit.foreign_placeholder`, never sampleconv): an AIFC of ADP9 frames, zeros as long as its piece's `BYTES` (a
number root of its program), and a zero book of order 2 with two predictors. sbc puts the zeros in the sample bank and
sfc the book in the font, and the patcher fills both from the player's own ROM: the sample's piece is its frames
(`MOD_FOREIGN_SAMPLE`, its hole sbc's `SampleBank_Mod_<NAME>_Abs` in the Audiotable segment) and the book's its 64
predictor bytes (`MOD_FOREIGN_BOOK`, sfc's `SF41_<NAME>_BOOK_DATA` in the Audiobank; the header, order 2 and two
predictors, is the mod's own). sfc shares a book between samples whose books are the same bytes; the patch makes it
never share a zero one (`sample_book_is_zero` in `tools/audio/soundfont_compiler.c`), so each placeholder keeps the
hole its piece fills, and `scripts/build.sh` builds the decomp's audio tools with the patch before the ROM. Without the
ROM the samples are zeros and play nothing, and his body, which alone reaches his block, isn't his. Instruments with the
same envelope and release share one (16 bytes each). The six samples in two instruments make the font 768 bytes, all
of the room it has (each sample 0x70: its header, book header, book and loop).

*The invariants.* Sequence 0 without the mod's lines is the game's byte for byte (and its fonts), and every
`NA_SE_MOD_*` has the same id in C and in sequence 0 (`tools/check_sfx.py`, every check.sh run): a sound of the mod's
is a line of `src/mod_sfx.def` and a `tools/sfx/<name>.py`, never a channel written into sequence 0 or a line put in a
bank table by hand (adding-things.md, "A sound effect").

*The gap.* The enemy and voice tables end in ids C has and sequence 0 hasn't (three and eight: an `#ifndef
_LANGUAGE_ASEQ` block), so the bank's next id in C isn't its next entry in sequence 0. The game never plays them, and
the mod mustn't: played, one indexes past its bank's table in sequence 0 and its channel runs the stray bytes there as
commands, or the silent channel below once the bank has lines
of the mod's; `tools/check_sfx.py` fails on C of the mod's (`src/`, the templates) that names one. Sequence 0
includes each table twice, counting the ids first and writing the table second; `mod_sfx_bank.h` counts the gap into
the ids the first time, and the second fills it with a silent channel (`CHAN_MOD_SFX_SILENT`, as the game's own
`CHAN_VO_LI_LASH` is), only when the bank has lines of the mod's. `tools/check_sfx.py` (check.sh) proves it every run:
sequence 0 assembled from the patched files with no line of the mod's is the game's own byte for byte, its fonts too;
with the mod's lines, every `NA_SE_MOD_*` is the same number in sequence 0 as in C, its entry in its bank's table is
its channel, nothing is undefined, the bank is within what sequence 0 reaches (sfx.h's limits: player 512, item 128,
environment 512, enemy 768, system 128, voice 512) and sequence 0 within its 16-bit offsets.

**The mod's own soundfont** is the instruments of `tools/instruments/<name>.py` (`tools/kit.py new-instrument`): each
a sample (a recording of the user's, a mono 16-bit WAV in `assets/audio/samples/Mod/`, or written by its `sample()`
on seqkit's synthesisers: `tone`, `bell`, `pluck`, `noise`), the note it sounds at its own rate, a loop or none (`LOOP`;
sampleconv takes a loop only from a WAV's smpl chunk, so a recording whose own isn't `LOOP` is played as a copy with
`LOOP`'s, `<name>.build.wav`, which the generator writes), an envelope and a release. `tools/gen_soundfont.py` writes,
when there's one: `assets/audio/soundfonts/Soundfont_Mod.xml`
(index 0x29, after the game's 41: the soundfont table has no gaps), `assets/audio/samplebanks/SampleBank_Mod.xml`
(index 3, after the game's 0 to 2; streamed from the ROM as the game's samples are, `CACHE_LOAD_EITHER_NOSYNC`), the
generated samples, the two in the ROM layout (`spec/mod_soundfonts.inc` and `spec/mod_samplebanks.inc`, at the end of
the Audiobank and Audiotable segments, two patch lines), and `assets/audio/sequences/mod_seq0_fonts.inc`, which
sequence 0 includes first (a patch line at its top). The decomp's own tools build them (sampleconv, sbc, sfc; the
Makefile reads `assets/audio/` beside what it extracts). In a sequence an instrument is `SF41_<NAME>`, sfc's header's.

The font is `CACHE_LOAD_PERMANENT` and in sequence 0's font list, so it's loaded with sequence 0 as the game starts
and never leaves the audio heap's permanent pool. That's what lets a voice work and keeps songs from fighting over
the font caches: a **voice** (a sound effect on the mod's instruments) is a channel of a bank whose own font is the
game's, so its channel switches to the mod's font (`font 2`: sequence 0's list is the mod's, then the game's two, and
the font command counts from its end, so theirs stay 1 and 0) for one tick while its layers take their instruments,
then switches back before the game's next sound on the channel could see it; a **song** names it beside Soundfont_3
(`seqkit.sequence(..., fonts=(3, "Mod"))`, every channel given the same `fonts=` and one on the mod's `font="Mod"`, its
program an instrument's name: a channel starts on the list's last font, so `sequence()` refuses one that names none),
and finds it loaded. With no instrument (the mod as shipped) the three includes are comments: no font, no bank, sequence 0 the
game's.

*The audio heap, measured.* Everything is in the 0x138000 bytes of `gAudioHeap`: the init pool (the permanent pool,
the AI buffers, the fonts' list) and the session pool, split per audio spec (`gAudioSpecs`, a scene's) into the caches
and the misc pool: notes, command lists, reverbs, sequence channels, the temporary sample cache (0xDC800) and last the
sample DMA buffers, as many as fit (`AudioLoad_InitSampleDmaBuffers` stops at the first that doesn't). Worked out from
the decomp (its sizes from IDO, sequence 0 and 1 assembled; the comment's 0x19BD0 for the permanent pool): the misc
pool is already short of the last DMA buffers in most specs (spec 0: 5376 bytes, about ten of the 24 small buffers
not there, 85 of 96; spec 0xB: 15392; specs 0xC and 0x10 to 0x14 have 5 to 58 KB to spare). So every byte the init or
permanent pool grows costs DMA buffers in most scenes: sequence 0's growth (the permanent pool is sized from
`Sequence_0_SIZE`, so a sound effect's channel bytes come off the misc pool), the fonts' list (20 bytes a font). The one
free room is the permanent pool's own spare, 0x430 bytes past sequence 0 and 1 and the game's three fonts: the mod's
font lives there, held to `seqkit.MOD_FONT_MAX` (0x400; about 240 bytes an instrument, so about four), which check.sh
checks by building it (sampleconv, sbc, sfc, IDO and the soundfont linker script). The mod's sound effects' bytes in
sequence 0 are held to `seqkit.MOD_SFX_MAX` (0xC00: once 0x800, at most four of spec 0's small DMA buffers, about
thirty sounds; the kilobyte more, for Mario's fuller voice, paid for by the temporary sample cache: below),
which `tools/check_sfx.py` measures (each sound from its channel to the next one's, and its table entry). Of both,
the trial build's own (its bell, its chime and growl, which `tools/kit.py trial` adds to the mod's) have room kept:
`seqkit.TRIAL_FONT_ROOM` (0x100; the bell is 240 bytes) and `TRIAL_SFX_ROOM` (0x80; the two are 64), and a line each
in the system and enemy banks (`TRIAL_SFX`). The mod's own are held to the rest (768 bytes of font, about three
instruments; 2944 of sequence 0; each bank's room less the trial's line), and the trial's copy to the room kept for
it, so a mod within its room passes the trial's check too and an error names whose room ran out. `kit.py list sfx`
and `list instruments` show the room less what's kept. The play test reads the real numbers
at every look at the memory: the misc pool's room past the DMA buffers, the permanent pool's, the DMA buffers
allocated, the temporary sample cache (which must fit: the run fails if it doesn't), the mod's font loaded, and the
audio spec the heap is split by (`AudioContext.specId`), its lowest kept for each spec it saw (a look while the heap
is being reset for a new spec, `resetStatus`, is passed over: its DMA buffers are 0 until it's done). The trial route
reads its three scenes' specs as it comes into each (3, 5 and 1: scenekit's for a dungeon, a hall and a field). Measured (the normal
route, locally): the misc pool at least 160 bytes free (in file select), 82 DMA buffers at the least (the title
screen's), the permanent pool 1072 bytes free (0x430, as worked out), 24 notes in play; the trial route, its 240-byte
bell in the mod's font, 96 bytes of misc pool and 832 of permanent pool. Specs 0 to 9 are one row of `gAudioSpecs`
(the same initialiser), so whichever of them a scene names costs the heap nothing; 0xA is file select's and the pause
menu's. The run fails under 78 DMA buffers (`tools/mod_memory.py` FLOORS: the 82 less the four the mod's sounds may
cost), and, once the mod has an instrument of its own, if its font isn't in the heap.

What each costs: a sound effect 4 bytes of the code segment (its parameters in sfx_params.c, a game file the size
budget doesn't count) and its channel's bytes in sequence 0 (from the misc pool, above); the font 16 bytes in each of
the soundfont and sample bank tables (code segment), 20 in the init pool, and its size in the permanent pool's spare;
samples nothing in RAM (read from the ROM as they play, through the DMA buffers).

*A body's voice font.* Mario's fuller voice (sixteen more samples of his, banks 8 and 10 of Super Mario 64's sound, the
piece `sm64_mario_voice_more`) is more than the permanent pool's spare holds, so its instruments are a second font of
the mod's: an instrument whose `FONT` is `"body"` (`tools/kit.py new-instrument --font body --foreign ...`; another
game's samples only) is in `Soundfont_ModBody` (index 0x2A, `SF42_<NAME>`, its programs from
`seqkit.MOD_BODY_FONT_FIRST_PROGRAM`, 4: a stray `font 3` with a low program plays nothing), `CACHE_LOAD_PERSISTENT`,
its samples in the same bank. `gen_soundfont.py` puts it in the ROM layout after the mod's own font and in sequence 0's
font list before it, so sequence 0 loads it again after every audio heap reset as it loads its other fonts, and a voice
on it names `font 3` (`seqkit.MOD_BODY_FONT_IN_SEQ0`: the list counts from its end; `seqkit.Sound` takes the font from
its layers' instruments, all on one font). A voice played while it isn't cached keeps the channel's old font and finds
no instrument: silent, never a crash. Its room is the persistent font cache's: three of the patch's lines in
`AudioHeap_Init` (`src/audio/lib/heap.c`) add `MOD_BODY_FONT_CACHE` to that cache and take `MOD_BODY_FONT_SAMPLE_ROOM`
from the temporary sample cache (`src/mod_audio_room.h`, which `gen_soundfont.py` writes from
`seqkit.MOD_BODY_FONT_MAX`, 0x800, and `MOD_BODY_FONT_ROOM`, 0xC40: the font's room, `MOD_SFX_MAX`'s raise and 0x40;
both 0 while the font has no instrument). The heap's total and the misc pool's room past the temporary sample cache are
as they were, so the sample DMA buffers stay as many; the temporary sample cache (0xDC800) is 1.4% smaller.
`scripts/check.sh` builds the font and holds it to `MOD_BODY_FONT_MAX`; `tools/check_sfx.py` holds sequence 0's list to
the mod's fonts first, each at its place from the end. A fanfare pops the persistent font cache's last entry when it
starts (`Audio_UpdateFanfare`), whether or not it pushed one; with the fanfare's font already loaded, that entry was the
body's font, and Mario was silent until the next heap reset (phase 9's join found it out at every fanfare: the school's
quest, the Clock Tower, each the second boss moment, the Master Sword, the third boss's defeat). So the patch's line in
`AudioHeap_PopPersistentCache` never pops it (`MOD_BODY_FONT_ID`, `src/mod_audio_room.h`), and the play test fails a
route on which it's out of the audio heap more than `BODY_FONT_OUT_MAX` frames in play (300: sequence 0 has it back
within a few of a reset).

*Not possible:* changing the game's own sounds or samples (they're the ROM's); long streamed audio (a sample is at
most 10 seconds, `tools/check_sfx.py`; a long piece is a song); more than the permanent pool's spare for the font
without trading DMA buffers for it (raising the pool is a patch line in `session_init.c` and costs the misc pool its
size); the ocarina bank.

## The actor traits table

Several features treat some actors specially: the hookshot goes through Link's things and the grass, the gathering
leaves bosses alone, telekinesis won't lift the blue warp, a time stop doesn't freeze Tatl. Each of them once kept its
own list of actor ids; now there is one table, `sActorTraits` in `src/code/z_mod_actor.c` (`src/mod_actor.h`), a row
per actor with its traits (`MOD_ACTOR_*`), and the features ask `ModActor_Has(actor, trait)`. **The rule:** an
actor that a feature treats specially gets a trait in the table, asked with `ModActor_Has`, never a list of actor ids
in the feature, and every `// Mod` actor has a row (`0` if nothing treats it specially).

| Trait | Asked by |
| --- | --- |
| `MOD_ACTOR_HOOK_PASSES` | `ModAbility_HookHolds`: the hookshot goes through Link, Tatl, the companion, telekinesis, the disguise, itself and the grass |
| `MOD_ACTOR_GATHER_IMMUNE` | `ModGather_IsImmune` (and through it `EnMarch_ClearOutside`): the Salesman, bosses, mini-bosses, Tatl, the mod's workings |
| `MOD_ACTOR_NO_LIFT` | Telekinesis's `EnPsi_FindTarget`: the mod's workings, trees, the blue warp |
| `MOD_ACTOR_TIME_STOP_EXEMPT` | a time stop's `ModCompanion_FreezeWorld`: the companion, the disguise, Tatl, the telekinesis cursor (not the moon's puddle) |
| `MOD_ACTOR_NOT_PERSON` | `ModNpcKills_CanKill` (the revolver, the truck's and the first boss's fire): Gold Skulltulas, rupees, Cremia's cart |
| `MOD_ACTOR_SPARED_BY_FIRE` | `ModTruck_CanBurn` and the first boss's `BossFirst_ClearTown`: the Happy Mask Salesman |
| `MOD_ACTOR_PROJECTILE` | the companion's guard (`EnCompanion_IsThreat`): Octorok rocks and Deku nuts among the props; the paddle sends them back at their sender |
| `MOD_ACTOR_FIGHT_KEEPS` | `ModBoss_ClearEnemies`: a boss fight's own actors (a claim's only, never a row's) |
| `MOD_ACTOR_BOSS_REMAINS` | The boss kit's `ModBoss_MustGiveWay`: the first boss's statue, in the boss list but no fight of its own (a waiting boss never gives way to it) |
| `MOD_ACTOR_BOSS_SIZED` | The boss kit's `ModBoss_MustGiveWay`: Link's colossus, not in the boss list but a boss's weight in memory (a waiting boss gives way to it) |
| `MOD_ACTOR_GAME_BOSS` | The fight rules' `ModBoss_GameFightOn`: a boss of the game's own in the boss list (Odolwa, Goht, Gyorg, the Twinmold, Majora, Wart, Igos, Gekko and its Snapper, Gekko's Mad Jelly): while one's there, each ability line's own fight rule is asked ("A fight of the game's own") |
| `MOD_ACTOR_NO_STOMP` | Link's contacts (`ModLink_Counts`, "What Link lands on and bumps"): never stomped or bumped, no bounce off it, no squash. Every game boss, boss remains and boss-sized row, every mini-boss (Dinolfos, Big Poe, Wizzrobe, Garo Master, Eyegore, Iron Knuckle, Gomess, Keeta, Bigpamet, the Pirates' Fortress fighters...), both Salesman rows; a new boss row has it (`new-actor`). Takkuri, the Po Sisters and the Bio Deku Baba stay stompable. A boss's own adds are stompable unless its fight claims them with it; a stand-in keeps its original's (below) |
| `MOD_ACTOR_ONE_PERSON` | Where an actor came from (`ModActor_OriginOf`, "NPC kills"): one of a kind, the same person in any scene his hours take him to, so a squash or a kill holds when he's elsewhere (Anju, Kafei, the Postman, Cremia, Gorman, Sakon, Guru-Guru, Madame Aroma). A row for some params names him among his actor's others |
| `MOD_ACTOR_MENDS_BLADES` | The flat blades' mending (phase 3): a flat blade's blow on it makes the blade whole (owl statues, gossip stones). Both are `AC_HARD`, so the blow never reaches the registry's `onHit`: the mending finds it itself |
| `MOD_ACTOR_BREAKABLE` | The blade registry's `onHit` (the struck notes, `gModBlade.struck`, read with `ModBladeSwing_Struck`: "The blade registry, and the blade slot"): a sword blow that lands breaks it (bushes and grass, pots, flowerpots, Keaton grass), so a blow on it is noted with its kind, for the gold leaf's sparkles. It breaks on its own AC flags whatever the blow's damage: whatever keeps one whole takes it first (`ModActor_Take`) |
| `MOD_ACTOR_POLE` | Link's kit's touch (`ModLink_Touching`, "Link's movement requests"): a body he overlaps that's a pole to climb, taken first (the trees `Obj_Tree` and `Obj_Yasi`: Mario's climb family grabs them) |
| `MOD_ACTOR_BATS`, `MOD_ACTOR_BATS_BACK` | What a feature on the launch kit bats ([Actors sent flying](#actors-sent-flying-the-launch-kit)): what goes into the sky (a bomb's body, a small rock, a pot, Keese, Tektites, Mad Scrubs, Bubbles, Dragonflies, Nejirons, Boes, Real Bombchus, Leevers), or bats and sees come back down (a Cucco). A row for some params picks a bomb's body from its blast (`BOMB_TYPE_BODY`) and a small rock from a boulder (`ISHI_SIZE_SMALL_ROCK`) |

The rules that aren't about which actor it is stay with the features: the gathering also spares anything in the boss
list, the NPC kills only take live NPCs and spare the Salesman until Link knows the Song of Healing. A row can be for
some of an actor's params only: the first row for the actor whose `(params & paramsMask) == params` counts, so the
telekinesis cursor (`EN_PSI_TYPE_CURSOR`) has its own row before En_Psi's row for any params. The rows are in actor id
order, because `ModActor_Has` searches them by halves.

`scripts/check.sh` (`tools/check_actor_traits.py`) fails when one of the mod's own actors (`// Mod` in the actor table)
has no row, so each new one is decided about (a row of `0` is fine), when the rows are out of order, when two traits
share a bit, and when a row the stomp's rule covers lacks `NO_STOMP`: every `GAME_BOSS`, `BOSS_REMAINS` and
`BOSS_SIZED` row, every actor whose profile's category is `ACTORCAT_BOSS` (read from the decomp's sources), and both
Salesman rows. It fails, too, when a stand-in (a place line's `MODPLACE_REPLACE`, the mod's actor standing in for a
game person) lacks one of its original's `JOY`, `NO_STOMP`, `NO_FIRE` or `NOT_PERSON`: what can't be done to the person
can't be done to the one in his place. And the flat blades' traits go only where they mean something: `BREAKABLE` on
a prop or a piece of the scene (its profile `ACTORCAT_PROP` or `ACTORCAT_BG`); `BATS` and `BATS_BACK` never both on a
row, only on what the paddle searches (`ACTORCAT_EXPLOSIVES`, `ENEMY`, `PROP`), and never with `GAME_BOSS`,
`BOSS_REMAINS`, `BOSS_SIZED`, `NO_STOMP` or `FIGHT_KEEPS`: a boss, a mini-boss or a fight's own is never batted away.
One row an actor (two features' traits on one actor are one row, `HOOK | BREAKS` for the grass): a second row for any
params is never reached.

A boss fight adds traits to its own actors while it's on: `ModBoss_ClaimActor` (the boss kit's fight rules, below), and
`ModActor_Traits` gives a claimed actor's traits with its row's. With no claim (every frame of the game today but a
template boss's bomb) it adds nothing at once, as it's asked of every actor in some loops.

## The boss fight

One boss's fight is on at a time, and it's that boss's: `ModBossFight_Begin(fight, play, boss, flags)` (in the boss kit,
`z_mod_boss.c`) takes it, `ModBossFight_Update` runs every frame from the boss's update, and `ModBossFight_End` gives it
back: when it's won, when Link's beaten, when the boss gives up, and always from Destroy. Only the owner's End does
anything (a second the first boss killed in its Init has nothing to end), and Begin says no while another boss's fight
is on. The owner is kept as a pointer and an actor id, compared and never read: an actor's memory goes to the next actor
spawned once it's gone. Every frame the boss row's `post` makes sure the owner is still in one of the actor lists with
that id, and ends the fight for a boss that went without ending it.

**The rule.** Anything else that mustn't happen mid-fight asks `ModBoss_FightOn()` (a fight begun this way, and not
ended), or `ModBoss_FightOnBesides(ACTOR_X)` for "a fight other than X's", never a flag of its own (an ability asks the
fight's rules instead: [The boss fight's rules](#the-boss-fights-rules)). The first boss's wait after a game over and
the truck's summon of him wait for any fight but his, the second boss's summon for any but the second boss's.

What a fight holds, by its flags, and what End puts back (only what Begin changed):

| Flag | Held | Put back |
| --- | --- | --- |
| `MODBOSSFIGHT_HOLD_CLOCK` | `ModClock_Hold(MODCLOCK_BY_FIGHT)`, again every frame in Update: the game's clock is one switch with no owner, and the swamp tour's boat, the Spirit House's owner, Kafei and the Skull Kid start it again when they're done. `ModClock` (`src/mod_timer.h`) gives the mod's holders (a time stop, a fight, the gathering) a bit each: the clock stopped at the first hold and started at the last release, unless it was stopped already when the first came | `ModClock_Release(MODCLOCK_BY_FIGHT)`: started again only if no other holder of the mod's has it |
| `MODBOSSFIGHT_NO_SONGS` | The Song of Time, Double Time, Inverted Time and Soaring restrictions set to 1, those that were 0 (the game then says "you can't use that here", z_message.c). The scene's start reads them only once | Only the ones it raised: the lairs' blue warp raises some of the same ones |
| `MODBOSSFIGHT_HOLD_ROOM` | The room's temp clear unset, and one enemy more counted from Begin to End (`ModBoss_HoldRoomClear`, the rooms module's): the game sets a room's clear only when the last enemy in it goes, so no death can | The count given back; the temp clear set when it's won (the doors open, as the Gekko's do) |
| `MODBOSSFIGHT_CONTINUE_HERE` | The game over's respawn point (`respawn[RESPAWN_MODE_TOP]`) moved to `fight->continuePos`, standing still (not in a grotto, and only on dry land). Begin called again by the owner with it moves the point to `continuePos` as it is then | The scene's own point, kept through a game over and its retry; while the scene is being taken down it's left for the next scene's start to sort out: back to the fight after a game over (and the continue choice), or put back |
| `MODBOSSFIGHT_IN_SKIN` | Link's skin body (the disguise mask's colossus) held, `ModSkin_HoldBody(boss)`, before the fight's rules are read: a fight fought in it, whose rules refuse the mask, never turns him back (the body updates before the boss's next frame: the Moon's first visual pass, finding 1). Begin called again by the owner holds it again | `ModSkin_ReleaseBody(boss)`: only its own hold |

`HOLD_ROOM` holds whatever order things update in (an earlier version unset the clear every frame, which
`Bg_Ikana_Shutter` and `Obj_Roomtimer`, updating before bosses, saw for a frame), but a room already cleared this cycle
opens its doors when it loads, and the game's Gekko, Big Slime and Gomess set the clear themselves. Update also says when
Link has left the fight (`MODBOSSFIGHT_LINK_LEFT`): another room, once the move is done, or past `fight->leash`; the
boss then ends it, lost, and goes back to waiting.

Which flags every boss passes is docs/boss-kit.md, "The rules every boss keeps" (the user's decision:
`MODBOSSFIGHT_HOLD_CLOCK | MODBOSSFIGHT_CONTINUE_HERE`, never `MODBOSSFIGHT_NO_SONGS`). The first boss and the second
boss begin theirs with them:

- **The first boss** (`FIRST_FIGHT_FLAGS`): phase one at Great Bay when the intro hands over, its point where Link
  stands then (inside the ring, within `BAY_MEET_RANGE`, facing the camp); phase two when the flyer's intro ends, its
  point the ring's centre, where the first boss found Link; phase three, its point where the lower arena puts Link (330
  from the centre on the Clock Town side, `BossFirst_LowerLinkSpot`). Phase three is still his from phase two when he
  rises out of the crash (Begin again moves the point), and begun afresh after a game over. He ends it when phase one is
  won, at the finale's reward, and in Destroy.
- **The second boss** (`SECOND_FIGHT_FLAGS`): when his intro ends, his point where Link stands then; ended at his defeat
  (won) and in Destroy.

**The continue choice.** The kit keeps the scene's own point and the fight's in statics, across the scene change. At the
next scene's start (`ModBossFight_OnSceneStart`), if Link is coming back from a game over to the fight's point
(`respawnFlag` -6, which only the game over and the Song of Soaring's "back to the entrance" set, and TOP still the
fight's point) and not as from an owl (`PLAYER_START_MODE_OWL`: that's Soaring), and the two points are more than 100
units apart, the choice waits. The boss row's `post` asks it on the first frame `ModLink_CanAct(CUTSCENE_CAN_START |
ON_GROUND | TIME_MOVES)` holds: Link held (`PLAYER_CSACTION_MOD_HOLD`, with the enemies and props halted), and the
two-choice box `MOD_BOSS_TEXT_CONTINUE` (0x3E44). "Back into the fight" lets him go, and nothing else changes: every
boss's waiting state waits on `ModBoss_CanStartCutscene`, which is false while there's text or Link is held, then meets
him as after any game over (the first boss's types are brought in by his stage's encounter lines; the second boss, who's
summoned, is summoned again by his own, a `MODBOSS_ENC_SONG` line, which takes `ModBossFight_TakeRematch`). "Where I
came in" puts the scene's own point back, forgets the fight's, and runs the game over's own way back (`func_80169F78`,
then `respawnFlag` -6, a black fade): Link arrives where the game over would have taken him without the fight, with no
damage (a void-out's -1 would cost a heart). A normal entry (respawnFlag 0), the Song of Time (2), a void-out (1, or -1,
-2, -5) or a warp song (-3) never asks it: the fight's point is put back to the scene's own then, as before.

**Title cards.** The game draws a boss's name card (`TitleCard_Draw`) from whatever texture it was given, for about
4.5 seconds (89 frames: fading in, held to frame 80, fading out). The mod's cards are in their actors' overlays,
which can be freed while the card is still drawn, so `ModBoss_ShowTitleEx(play, tex, width, height, x, y, silent)`
copies the card into a buffer of the kit's
(`MOD_BOSS_TITLE_BYTES`, 8 KB of the code segment's zeroed data: two 4 KB TMEM loads, the most the game can draw, and
the size of the largest card the mod has, the fire power's and the march's 128x64) and shows it from there; the
cards are all 128 wide, which divides 4096, so the copy is laid out as the texture was and the game's second load
(from 4 KB in) finds the same rows. It refuses a size the game can't draw (as `texkit.check_card_size` does), plays
the title sound unless `silent` (the pickups play a fanfare instead), and `ModBoss_ShowTitle` is its 128x40 form at
the game's place with the sound. Every card of the mod's goes through it, and the actors that showed one go at once
(the fruit on its tree, the pickpocketing, the shard on the floor, the awakening). `ModBoss_TitleShowing` says whether
a card is up. One buffer is shared: a card shown over another of the mod's replaces it at once, as the game's do, but
the frame being drawn while it's copied can show part of the new one, so wait for `ModBoss_TitleShowing` first. The
card's state (`titleCtx`) is the kit's alone (`tools/check_kit_calls.py`).

## The boss fight's rules

**The rules.**

- Every item, power and ability has a line in the ability registry (`src/mod_ability.h`, `src/code/z_mod_ability.c`)
  with its fight rule, and every use of one asks the kit's fight rules where it's used: `ModBoss_Allows`,
  `ModBoss_TryUse` on a press, `ModBoss_Spend` for what a heal or refill gives; never `ModBoss_FightOn()` or
  `MOD_LINK_NO_FIGHT`. A refused item greys out on its C button. `scripts/check.sh` fails when a line is missing or its
  rule is asked nowhere.
- A line whose flags and fight rule are data, not its columns (a data-driven item's: the Zelda maker's, whose use is a
  project's record, maker/README.md, "Items"), is an asked line: a row of the registry's `sAsks` (`ModAbilityAsk`,
  `src/mod_ability.h`), as an item whose icon is data is a row of the item registry's `sLooks`. Its function is given a
  copy of the line (its columns are the stand-in's, with no data) and writes what the thing can do now into its flags
  and fight rule; `ModAbility_Find` and `_Flags` answer with that wherever the line is read (the fight's rules and
  budgets, a body's or a minigame's refusals by flag), so a boss reasons over the true flags. The registry keeps the
  answer to a line's rules, which `check_abilities.py` can't read in data: a fight rule that fits its flags (limited
  only for a heal or a refill; else the column's, or allowed), never `MOD_SEEN_AS_HUMAN`; `MOD_IS_MASK` only for a
  thing worn on Link's face (refused while he wears another, taken off when he puts one on). The last answer is
  `gModAbilityAsked`, which the play test reads. It's asked every time the line is (a fight greys the C buttons every
  frame), so it reads its data cheaply.
- A boss changes a rule only for its own fight (`ModBossRules_Set` in its `fight.rules` before `ModBossFight_Begin`,
  or `ModBossRules_Change` from its update for a later phase).
- No line is limited by default (the user's decision: heals stay unlimited for the first boss and the second boss), and
  the time stop is never refused.
- A fight's adds and props are claimed (`ModBoss_ClaimActor`, `MODBOSS_CLAIM_ADD`), so the gathering, telekinesis
  and `ModBoss_ClearEnemies` leave them alone.
- A cutscene that isn't a boss's own waits on `ModBoss_CanStartSideCutscene` (an event's `ModEvent_CanStartCutscene`),
  a boss's on `ModBoss_CanStartBossCutscene`. What waits for its cutscene outside a boss waits on the side gate
  (`ModTrigger_ForCutscene`, `ModRoom_Init`, then `ModEvent_CanStartCutscene` and a `ModBossCsGate`: [Puzzles and
  events](#puzzles-and-events-the-kits-general-names)).

What Link may use in a boss's fight is the boss kit's (`src/mod_boss_rules.h`, `src/code/z_mod_boss_rules.c`, its own
dispatcher row `boss_rules`). Every line of the ability registry has a fight rule, the kit's default for every fight:
`MOD_FIGHT_ALLOWED`, `_LIMITED` (within the fight's budget: health for a line that heals, magic for one that restores
it) or `_REFUSED` (refused with the error sound, or greyed out on its C button). A boss changes a few for its own fight
in its `ModBossFight`'s `rules` before `ModBossFight_Begin` (`ModBossRules_Set`, up to 8, with `MOD_FIGHT_DEFAULT`, 0,
for an unused slot, so a zeroed fight has the kit's rules; `refuse`, `MOD_CAN_*` bits, to refuse every line that can do
one of them, such as every heal, where a line of its own doesn't say otherwise; and its budgets and `psiHoldMax`, 0 for
the kit's). Begin
copies them into the kit (`ModBossRules_OnBegin`: the boss's own struct can go), and the fight's release drops them.
A time stop is always allowed, whatever a boss says.

Every use asks the kit, never a fight flag: `ModBoss_Allows(play, kind, id)` (true outside a fight), `ModBoss_TryUse`
(the same, with the error sound, for a press) and `ModBoss_Spend(play, kind, id, amount)` (what a heal or refill may
give: a limited one draws its budget down). Where each line is asked:

| Line | Asked by |
| --- | --- |
| A pouch item | `ModItem_Press` before anything else, unless the item is on (its press turns it off); its C button greys out (`ModBoss_ItemBlocked`); the truck's and the flyer's doors (getting in is calling it) |
| Any item of the game's | Its C button (`ModBoss_ItemBlocked`, from the patched `Interface_UpdateButtonsPart2`): the mod's items and the Fierce Deity's Mask took the game's restrictions in a branch of their own before the game's, which now asks it, and so does any item of the game's a fight refuses. A transformation mask is its form's line, a worn mask its mask's; neither greys while worn (its button takes it off), nor an item that's on. The Giant's Mask keeps its own rule, which comes first. A mask the game puts on by itself asks it too (the patched `Player_ProcessItemButtons`: a worn mask gone from its button is swapped for the mask that button holds now, as the pause menu's equip leaves it, never through the button's status): refused, the worn one comes off instead |
| The companion | Its barrage and heal (`MOD_POWER_COMPANION_BARRAGE`, `_STAND_HEAL`: asked before the magic is spent, the heal's health through `Spend`); out (`_STAND_OUT`): dismissed by the kit's row while refused |
| A transformation's B ability | `EnMaskDisguise_UseAbility` (`TryUse` by its type; the Cow's and Anju's heal and the Bremen's refill through `Spend`), its held glide, float and guard (held only while allowed) |
| The revolver, the wind-up | Their shot and their wind-up (`MOD_POWER_REVOLVER`, `_WIND_UP`) |
| The fire power's fire | Its attacks (`MOD_POWER_FLAME`), with its needs |
| The hookshot | `ModAbility_HookHolds`: anything (`MOD_POWER_HOOKSHOT_ANY`), and the fight's boss (`_HOOKSHOT_BOSS`) |
| The flash chain | Its readiness each frame of a full charge (`MOD_POWER_FLASH_CHAIN`: `Allows`), its hand-off (`TryUse`); its hold isn't taken in any boss fight at all (`ModBoss_FightOn`, `ModBoss_GameFightOn`: the hold's own rule, as the fire power's fist's), so there the spin is the game's own |
| Telekinesis | Its press; on (`_TELEKINESIS`): turned off by the kit's row while refused; the fight's boss (`_PSI_LIFT_BOSS`, refused) only for `psiHoldMax` frames at a time (`ModBoss_PsiMayHold`) |
| Driving, flying | The vehicle's power (`_DRIVING`, `_FLYING_FLYER`): put out by the kit's row while refused |
| The awakened Master Sword's ghost blades | Each throw (`MOD_POWER_GHOST_BLADES`, allowed): the watcher asks `ModBoss_Allows` at the swing, and a swing it refuses throws none (`refused` counted) |

The row runs in `frameWorld` (not in stopped time) and ends only a power the fight refuses that came on before the fight
began. `tools/check_abilities.py` fails when a line's rule is none of the three, a limited line neither heals nor
restores magic, or a line's rule is asked nowhere (its `NOT_ASKED` names the three that aren't, and why), and when an
item's needs say `MOD_LINK_NO_FIGHT`. No line is limited: heals and refills are unlimited in the first boss's and the
second boss's fights, the user's call; a future boss limits them with its own rules.

**A fight of the game's own** (a lair's boss, a temple's mini-boss: an actor of the boss list with the trait
`MOD_ACTOR_GAME_BOSS`, `ModBoss_GameFightOn`) is a boss fight for the rules too, while no fight of the mod's or
minigame is on: `ModBoss_Allows`, `_TryUse`, `_Spend` and the greyed C buttons answer by each line's own rule, refused
staying refused and nothing limited (the game's bosses set no budget). So what a line refuses in the mod's fights (the
truck and the flyer called up, colossus mode, the fire power, the shard) it refuses against Odolwa, Goht, Gyorg,
the Twinmold, Majora, Wart, Igos and Gekko, now that the vehicles and the colossus aren't kept out of their rooms by a
scene list; what's on already isn't put out (the row runs for the mod's fights and minigames, and driving and flying
are allowed lines anyway). `ModBoss_FightOn` stays the mod's fights' alone.

**A minigame's rules** (6.10, `mod_game.h`) are the same machinery: while no fight is on and a minigame's actor has
begun its game (`ModBossRules_GameBegin`, from its overlay kit's `ModGame_Begin`), `ModBoss_Allows`, `_TryUse`,
`_Spend`, the greyed C buttons and the row's turning off of what's on answer by its rules: a line of its own if it has
one (`ModBossRules_Set`, allowed or refused: a limited line has no budget outside a fight), else refused if the line can
do anything the minigame refuses (`refuse`: ability registry flags, `MOD_IS_VEHICLE`, `MOD_CAN_TRAVEL`...), else
allowed. A time stop is never refused. With no minigame on, the kit answers exactly as before; a fight that
begins takes over (its rules are asked), and the minigame quits. Only one is on at a time, owned by its actor, and it
ends with its game, its actor's Destroy or the scene.

**A body's standing rules** are the third source, on top of the other two: while Link is a body of the body kit's
([Bodies on Link: the body kit](#bodies-on-link-the-body-kit)), its line's `rules` (a `ModBossBodyRules`: a
`ModBossRules` of lines, allowed or refused only, and a `refuse` mask of registry flags, read the same way as a
minigame's by `ModBossRules_Standing`) are asked first by `ModBoss_Allows`, `_TryUse`, `_Spend`, the greyed C buttons
and the row's turning off of what's on, wherever he is (`ModBody_Rules`, NULL for Link's own body). What they refuse
is refused in every fight and minigame too; what they allow is as the fight or the minigame says. A time stop
is asked before them, so no body refuses it, and no body refuses the Song of Time (`tools/check_bodies.py`). Adult
Link's (`gModBodyRulesAdult`, `z_mod_boss_rules.c`): the Giant's Mask (a giant is a body of its own), the D-Up disguise
of the character masks (`MOD_POWER_DISGUISE`, asked by `EnMaskDisguise_IsAllowed`: the error sound at the press, and a
disguise carried in is reverted), and everything that is a vehicle or travels out of the Temple (`MOD_IS_VEHICLE |
MOD_CAN_TRAVEL`: the truck's and the flyer's keys and the third boss's head greyed on C, a song of the mod's that warps
refused at its note, a game song's warp line not holding), with two lines allowed above the mask: the Ocarina of Time
(each song decides for itself) and the Prelude of Light (to the pad, in his home). The transformation masks stay his
(the user's call: a Zora is drawn a Zora, and with the mask off he's adult again); so do the other masks, worn as
masks.

Mario's (`gModBodyRulesMario`): one mask at a time. Every mask of the game's has a line in the ability registry, and
`MOD_IS_MASK` is on each and on every form's but the human's (on the lines, never ORed in by code:
`tools/check_abilities.py` keeps it there and nowhere else), so his `refuse` mask greys them all on C; with it
`MOD_IS_VEHICLE`, `MOD_CAN_REACH_FAR` and `MOD_CAN_EXPLODE` (the bow, the hookshot, bombs, bombchus and the keg: his
hands hold nothing), and lines refusing the D-Up disguise, the charm (a mask of the mod's), the Deku Stick,
Link's own throws and poses that no flag of theirs refuses (the Deku Nut, whose line is a stun's; the Pictograph Box
and the Magic Beans, with no line: Player's own actions, his moves let go to), and every blade (`MOD_POWER_BLADE`, a blade in his hands: B empty for the game's reads, `ModBlade_BItem`, and a blade on C,
the Great Fairy's Sword, greyed, `ModBoss_ItemBlocked` asking `ModBlade_IsBlade`); the Elegy of Emptiness is refused
him by its game-song line (`MOD_GAME_SONG_MARIO_ELEGY`).
The fire power's fire, which reaches far, has a line allowing it back (a power of his own). His moves' two power lines
(`MOD_POWER_MARIO_JUMPS`, `_BLOWS`, both allowed) are asked on each press and blow frame and reported in
`ModAbility_Active` while used (`gModBodyOwn.powers`), so a boss sees him jump high and strike.

The rest of the fight's rules:

- **Cutscenes mid-fight.** `ModBoss_CanStartCutscene` also waits while time is stopped (a cutscene ends a time stop).
  `ModBoss_CanStartBossCutscene(play, boss)` adds "no other boss's fight on", for a boss's own;
  `ModEvent_CanStartCutscene(play)` (a boss's `ModBoss_CanStartSideCutscene`) adds "no fight on", for everything else:
  Tatl's first lines, the gathering's relic, the reborn notice, the march's awakening and Giants, the prologue, the
  first boss's meeting with the flyer (the moon's puddle asks `MOD_LINK_NO_FIGHT`). No reservation for an item's press:
  the actor it spawns starts its cutscene in its first update, in the same frame, before any boss updates.
- **The fight's own actors.** `ModBoss_ClaimActor(play, actor, traits)` gives one of the fight's (an add, a prop, a
  projectile, a reward) actor traits while the fight is on; `ModActor_Traits` adds them, so the gathering and the
  march, telekinesis, the hookshot, the NPC kills and the fire leave it alone by asking what they always asked.
  An add needs `MODBOSS_CLAIM_ADD`: the gathering freezes an unclaimed one for good, and a fight that wants it beaten
  can't be won. Each claim keeps the actor's id; claims on actors gone are dropped at the next claim, and all of them
  when the fight ends or the scene does.
- **Link leaving.** `ModBoss_PlayerLeft(play, boss, arena)`: a scene change under way, or the arena fetched him back
  from well outside (`arena.fetched`). The room and the leash are `ModBossFight_Update`'s; a game over and the songs
  never show (the boss is frozen through them, and a game over reloads the scene).
- **Telekinesis and the fight's boss.** `ModBoss_PsiMayHold` (above); `ModBoss_KeepPlaced` puts a boss that was
  frozen (perhaps carried) and is over the void or deep water back where it last stood, inside its arena.
- **Aim and body.** `ModBossTarget` (Link's body, the Stone Mask, walls, the Elegy's shells, broken with a puff and
  `Actor_Kill`) and `ModBoss_SetHurtBody` (`colChkInfo`'s cylinder, what the game's own range tests read; the
  revolver's bullet goes into the colliders themselves, `ModActor_LineHits`, the first person, enemy or boss on its
  line).

## The boss kit's ground, arena and sky

What the ground is, the wall round a fight, Link over pits, how a boss moves, and the weather are the boss kit's
(`src/mod_boss_terrain.h`, included by `mod_boss.h`, and `src/code/z_mod_boss_terrain.c`, its own dispatcher row
`boss_terrain`, which only forgets the arena holding Link and the fight's void-out point at a scene start). Everything
in it is a query or runs from a boss's own update, so a time stop freezes it. What it rests on:

- **The ground.** `ModBoss_ProbeGround` is the game's floor raycast (`BgCheck_EntityRaycastFloor5`, which takes the
  highest floor strictly under the probe, with no limit on the distance) with what Player does on that floor read from
  its surface type: floor property 5, 12 and 13 are the pits' floors (Player voids out over one once he's under 100
  over it, has fallen 400, or is under -4000), floor type 9 voids him the moment he stands on it, types 2 and 3 burn,
  an exit index is a loading zone. With an actor the raycast skips that actor's own platform, and counts the floors
  only Player stands on when the actor is Link (a NULL-actor raycast skips those). Water is found by
  `BgCheck_GetWaterSurfaceNoBgId`, which only looks at the water boxes of Link's room: a boss in another room sees no
  water. `ModBoss_IsDryLand` and `_OpenGround` are older and answer as they always did (a few of the kit's own tests,
  the truck's and the flyer's spots are picked on them; the first boss's, since B3, on `ModBoss_SnapToGround` and
  `ModBoss_CanStandAt`).
- **Placing.** `ModBoss_SnapToGround` looks just above a point first and only then from higher (from far above, the
  raycast lands on roofs, bridges and balconies); `_GroundBelow` never looks from over the ceiling above a point.
- **The arena.** Every Place (the first boss's four rings are circles) gets the whole of the rules: the older ring
  (`ModBossArena_Place`, which put Link out of a vehicle at its wall) is gone. Fire and shock strike him at the wall
  through `ModBoss_Strike`, unblockable. It does nothing while Link is being voided out or put back (`PLAYER_STATE1_20000000`,
  `PLAYER_STATE3_10000000`) or a scene change is on: moving him then can't undo the void-out and fights Player's own
  placing of him. A vehicle seats Link again every frame, so it's the vehicle that's held at the wall. Only one arena
  holds him in a frame (the first to update, by pointer and frame). The roar is one sound source kept up every 8
  frames: the pool has only 16.
- **Pits.** Player's void-out, once it's begun (`func_80834104`: `PLAYER_STATE1_20000000 | 80000000` and the void
  action, which starts the scene change the first time it runs), can't be undone from the code segment, so
  `ModBossSafety` catches him a few frames before Player's own thresholds (bosses update after Player). Deep water a
  Goron sinks in voids him at once with no fall, so the edge guard keeps him from walking in. `ModBoss_SetRespawn`
  writes the game's void-out point (`RESPAWN_MODE_DOWN`, as a door's room entry does); a game over uses `TOP`, which the
  fight's continue point already sets.
- **Moving.** `ModBoss_Steer` feels with a line test at half the boss's height and a ground probe ahead, never
  `Actor_TestFloorInDirection` (which runs the live actor's background check and carries it on its platform). A leap
  is solved for the game's own integration (gravity added to the velocity, then the velocity to the position, each
  frame).
- **The weather.** Rain is the Song of Storms' (`PRECIP_SOS_MAX`, held every frame, even and under 60: at 60 soft
  soil acts as if it rains and beans sprout); snow is drawn only by an `Object_Kankyo`; lightning is the sky's flash
  on the boss's own clock (`ModBoss_FlashLightning`), never the game's storm state, whose strikes go on in stopped
  time; the light is the scene's offsets as they were plus the boss's; `zFar` is written by the game's own lights and
  cutscenes too, so `ModBoss_SeeFar` is asked every frame.

## The boss kit's fighting

What hits a boss and how it fights are the boss kit's (`src/mod_boss_combat.h`, included by `mod_boss.h`, and
`src/code/z_mod_boss_combat.c`, its own dispatcher row `boss_combat`, empty: it keeps nothing of its own). Everything in
it runs from a boss's own update or only draws, so a time stop freezes it; what puts a collider up or reaches Link
checks `ModBoss_TimeStopped()` too, because a boss gets one more update as a time stop begins (En_Stand starts it in its
own update, and the freeze is put on in the next Player update). What it rests on:

- **The damage table.** Its first number picks one of the game's multipliers (`sDamageMultipliers`: 0, 1, 2, 0.5,
  0.25, 3, 4), and the table's line is chosen by the highest bit of the blow's `dmgFlags`. A blow under 1 damage with
  effect 0 isn't a hit at all (no `AC_HIT`, no bounce), so an immune line that should clang carries an effect
  (`MODBOSS_DMGEFF_CLANG`). The game's `colChkInfo.damage` is the most of all of an actor's colliders' blows and its
  `damageEffect` the last element's, set even through a hard collider, so `ModBossHurt_Read` works out the hit
  element's own (`CollisionCheck_GetDamageAndEffectOnElementAC` and the element's defence).
- **Stale blows.** Collisions run at the start of a frame and `colChkInfo`'s damage and effect are cleared after every
  update and every skipped one (a freeze timer, a time stop, telekinesis's hold), while the collider's `AC_HIT` stays.
  A blow is trusted only while the actor's damage or effect is still set, which every fresh blow leaves (the game drops
  one with neither); only then is the attacker read (the same frame: an arrow that hit is killed in its own update, but
  freed only the next frame). A clang off a hard collider leaves neither, and is reported without its attacker.
- **What hit.** The mod's weapons borrow the game's bits (En_Stand `DMG_ZORA_PUNCH`, En_Psi and En_Truck
  `DMG_GORON_PUNCH`, En_Mera_Fire `DMG_FIRE_ARROW`, En_Heli `DMG_NORMAL_ARROW`, En_Mask_Disguise `DMG_SWORD`, `_SPIN_ATTACK`
  and, for the revolver, `DMG_NORMAL_ARROW`), so `ModBoss_HitSource` asks the attacking actor first. En_M_Thunder is
  both the spin attack's energy and the Fierce Deity's beam (`DMG_SWORD_BEAM`).
- **Parts.** Hardness is a whole collider's (`AC_HARD`), so a body of parts is a soft and a hard `ColliderJntSph` with
  an element per part in each, the role switching which is live. A sword is tested against each collider on its own,
  so a swing across armour and body in one frame both recoils and lands: the kit drops the soft blow (as Odolwa). A
  sword that bounces recoils before Player tests its shock (`atHitEffect` 1), so an electrified part is soft.
- **Hitboxes.** Player's reaction to a collider's blow is its element's effect (1 burn, 2 ice, 3 shock, 4 knockdown,
  7 shock and down, 9 burn and down); fire on a Deku or Zora on the ground and ice on a Zora kill him with a respawn
  that reloads the scene. AT alignments are a mask, and other actors read their table by the blow's highest bit, so a
  hitbox that hits them strikes with one bit (`DMG_EXPLOSIVES`). Player takes no collider damage while he has a parent
  (Epona). The Zora barrier stops a collider's blow only in a frame its own field hits the attacker.
- **Hit-stop and slow motion.** The boss's `freezeTimer` at `frames + 1` skips `frames` updates; a time stop only ever
  tops it up, so a hit-stop never cuts a stop short. Slow motion is the game's own hold (`freezeFlashTimer` 1: the next
  frame skips collisions, actors and effects); every held frame writes `envCtx.fillScreen`, so it ends a screen fill,
  and it drops Link's presses: cutscenes only. The death's finishing blow is `Enemy_StartFinishingBlow` (a frame, then
  four held with grey flashes).
- **Status effects.** `Actor_DrawDamageEffects` plays its looping sound through the actor it's given and scrolls by
  `gameplayFrames`, which runs on in a time stop: the kit passes no actor then (silent), and the effect still shimmers.

## The boss kit's presentation

How a boss shows itself is the boss kit's: its camera and director (`src/mod_boss_cam.h`, `src/code/z_mod_boss_cam.c`,
dispatcher row `boss_cam`) and the rest of its presentation (`src/mod_boss_show.h`, `src/code/z_mod_boss_show.c`, row
`boss_show`), both included by `mod_boss.h`. A boss calls all of it from its own update (or its draw), so a time stop
freezes it; what the kit runs from its rows (the health bars, the orphaned flash, the quakes) checks
`ModBoss_TimeStopped()` itself. What it rests on:

- **Starting a cutscene.** `Play_InCsMode` doesn't see the game's camera cutscenes (CutsceneManager: a door, a chest, a
  switch's pan), a room loading or a fairy's revive, so `ModBoss_CanStartCutscene` asks for those too, and for a free
  sub-camera: the game has three (`Play_CreateSubCamera` gives `CAM_ID_NONE` when they're taken, and its own
  cutscenes take one without asking), and `ModBossCam_Start` with none changes nothing and says so (it used to hold
  Link and hand the screen back to the main camera). A cutscene action asked for in mid-air is cancelled until Link
  lands (Player's handler), which is why `ModBoss_ReadyLink` and the gate wait for the ground; CanStartCutscene doesn't,
  because a blow's hang-on rule asks it and a jump attack lands in the air. `haltActors` is Player's own halt
  (`haltActorsDuringCsAction`, read as his hold begins: ENEMY and MISC actors, never BOSS).
- **The camera's lens.** The view's field of view and roll are the camera's own (`camera->fov`, `->roll`, which the
  view builds its up vector from, quakes added on top), and a sub-camera's handler (`Camera_Unique6`) never touches
  them, so what the kit writes from the boss's update stays. A sub-camera starts at 60. `Play_SetCameraFov` doesn't
  check its camera, so the kit sets it only while the camera is still its own (the uid). A shake goes into the view's
  copies of eye and at only: `ModBossCam_End` hands its eye and at to the main camera. There's no `tanf`: a two-shot's
  half-angle is sine over cosine, wider across by the screen's shape.
- **The director's text.** `Message_StartTextbox` sets the box's mode at once, so the next frame's Tick sees it up;
  the clock waits for `msgMode == MSGMODE_NONE`. A cue that speaks without holding can't use `ModBoss_Say` (it refuses
  in a cutscene, and a kit cutscene is one); it only waits for no other box.
- **The screen's fill.** `R_PLAY_FILL_SCREEN_*` are one set of registers. Player's respawn fade (`Player_Action_1`, a
  void-out, a Deku drowning, the fire power's sinking) runs on `R_PLAY_FILL_SCREEN_ON` as a signed speed (starting from
  0, ending when the alpha goes under 0), so a 0 written in its end leaves Link held for good; `Player_Init` clears it.
  The kit writes only `ON` 1, only while it's 0 or the kit's own, lets go while `PLAYER_STATE3_10000000` (his respawn
  fade) is set, and takes off a fill whose owner stopped updating it for 6 frames (not in stopped time, nor while
  `freezeFlashTimer` holds frames). The fill is drawn into the scene's lists, so the title card, the HUD, the bar, the
  letterbox and text are all over it.
- **Text in a fight.** A `FADE(n)` box closes itself; a plain one is closed by A, B or C-up (a sword swing). The box's
  actor is only read to place it in its first frames, so `ModBoss_Say` passes none and its header places it (position
  1: the top). Player turns a targeted actor's `hintId` into the message 0x1900 plus it on C-up; 0x19xx text doesn't
  exempt its actor from the BOSS freeze while Link talks, so the fight holds still, as the game's. A negative
  `tatlTextId` makes Tatl speak by herself; Player clears it after his update every frame, so it's asked for again
  every frame until she does (on the ground, in the water or on Epona). 0x1965 is free of the game's own text (the text
  table is searched in order, the game's first): the game's 0x19xx text ends at 0x1964, which
  `tools/check_game_text_ids.py` asserts whenever the ROM's text is extracted (check.sh and the build).
- **The music.** `Audio_PlayBgm_StorePrevBgm` stores the playing sequence as the one to come back to only if it isn't
  `SEQ_FLAG_RESTORE`, so a phase theme over a game theme that isn't keeps the scene's by hand. Tempo and frequency are
  reset when a sequence starts; volume scales persist until an audio reset, so the kit puts back a hush it made, at the
  latest at the next scene's start. The game's bosses play `NA_BGM_CLEAR_BOSS` on the main music in their rooms; in the
  open, a fanfare (`Audio_PlayFanfare`) plays over the scene's music.
- **Quakes.** The game has four quake requests at once, for everyone, and takes the one with the least time left when
  they're full. Quakes run from the camera's update, which no actor freeze reaches.
- **The health bars and the name.** A texture drawn from an overlay can be freed before the frame's drawn (the graphics
  task runs while the next frame updates), so a name over a bar that lingers after its boss is the kit's copy, as the
  title card is.
- **The HUD's hints** (`src/mod_hud.h`, `src/code/z_mod_hud.c`, row `hud`, not the boss kit's: anything's): each feature
  asks `ModHud_Hint` every frame it shows a hint (a texkit `hint()` strip, 128x16 IA8, where it wants it), from its Draw
  or a drawHud row, never from Update (a frozen actor's would vanish); the row draws them with the interface, a block
  (one owner's hints asked one after another) that would overlap one placed before it this frame going up above it, kept
  together, never off the top. Hints asked in a frame the interface didn't draw are dropped. A hint is in the ROM only
  (`mod_hint_static`): the first frame it's asked for, the HUD reads it from the ROM into a slot of its cache
  (`MODHUD_HINT_SLOTS`, 8 of 800 bytes in the code segment: the most that show at once, the companion's three and the
  colossus's five; the fire power's show only where the fire can be used, never in a vehicle or a disguise, and go out
  at once as telekinesis takes L), and draws it where its band is in the strip. In the ROM a hint is its band of rows
  (`MODHUD_HINT_BAND_TOP`, `_ROWS`: 12 of its 16, the empty ones round the text left out) in CI4 after a palette of IA16
  colours, each one of the strip's IA8 values as the RDP widens it (a nibble repeated), so it looks exactly as the IA8
  strip did at half its bytes (texkit's `rom_hint_bytes`). A slot keeps its hint while it's asked for each frame, and
  goes to another only once it's been asked for in neither this frame nor the last (the RDP can still be drawing the
  last frame from it): a block with a hint that finds no slot, or no room in the stack, shows none of its hints that
  frame, never part of the block, and comes whole a frame or two later. A hint in RAM (the quest log's notice, IA8) is
  drawn where it is. Every hint of the mod's is in the ROM file (the colossus's, telekinesis's, the companion's, the
  truck's, the flyer's, the gun's, the fire power's), none in an overlay or the code segment. The fire power's, the
  companion's and telekinesis's are on it (they overlapped at x 22), and so are the pickpocketing's and the truck's and
  the flyer's controls (their two strips one block each, at x 22 too). No play-test step drives either, so that last
  move is shown by the stack's own rule, not a trace.
- **The HUD's numbers** (`ModHud_Number`, the same row, 6.10): a number in the game's own counter digits, asked for and
  drawn like a hint (before the hints, where it asked to be), with an icon of the interface's own beside it if asked
  (`ModHud_Icon`): a minigame's score, a scene's small keys
  ([Timers, minigames and the quest log](#timers-minigames-and-the-quest-log)).
- **The HUD's meters** (`ModHudMeter`, `src/mod_hud.h`; drawn by the overlay kit `src/kit/mod_hud_meter.inc.c`,
  `ModHudMeter_Draw`, every frame it shows, from Draw or a drawHud row): a row of icons under Link's hearts and his
  magic meter (`MODHUD_METER_ICONS`: their rows read from his heart containers and magic level, each icon in its own
  colour, faded with the hearts) or a bar with a target zone and a marker (`MODHUD_METER_BAR`, where it asks to be).
  The kit places it too (a meter on one placed before it this frame goes below it, a bar above it); the code segment
  only keeps where this frame's went (`ModHud_Meters`: `MODHUD_METERS_MAX` a frame, each one's owner and what it
  covers, read in RAM by whoever checks it), and the hints then stack clear of them as of each other. The placing and
  the drawing are the includer's bytes: the code segment's room is the actors' heap's (a code-segment module that
  draws only an icon row defines `MODHUD_METER_ICONS_ONLY` before including it, and the bar's bytes are left out: the
  fire power's fire hearts, from its drawHud row; the pickpocketing's timing bar, a `MODHUD_METER_BAR`, from the
  truck's Draw).

## Boss encounters: spawning, triggers and what a fight remembers

When and where a boss is, and what its story keeps, are the boss kit's (`src/mod_boss_spawn.h`,
`src/code/z_mod_boss_spawn.c`, dispatcher row `boss_spawn`, included by `mod_boss.h`). A boss asks all of it from its
own update, so a time stop freezes it; the row only notes what Link does (in stopped time too, as Link can play and
talk then) and spawns from its `frameWorld`, which the dispatcher skips while time is stopped. What it rests on:

- **Spawning.** `Actor_Spawn` runs the new actor's Init inside it, whenever its object is loaded, in stopped time and
  mid-fight alike: an Init sets only itself up, and `ModActor_Spawn` (a boss's `ModBoss_Spawn`) freezes what it spawns in stopped time. It returns
  NULL at 255 actors, with no memory, when the actor's object isn't in the scene, and for an ENEMY-category actor in a
  room cleared for the cycle (`Flags_GetClear`, the permanent bit; only `ACTOR_BOSS_05` is let through); a non-NULL
  result whose Init killed itself is gone at once. An actor gets the current room (or its parent's) and dies with it at
  a room change unless its room is -1. Moving one out of the enemies (`Actor_ChangeCategory`, done at the end of the
  frame) calls `Actor_RemoveFromCategory`, which clears the room when it was the last enemy of `curRoom`, so
  `_NOT_ENEMY` sets its room to -1 in the same frame. A gone actor's memory (`ZeldaArena_Free`) is handed to the next
  one spawned, so a kept pointer is compared in the lists, with its id, before anything of it is read
  (`ModActor_Alive`, a boss's `ModBoss_ActorAlive`, which the NPC kills and the fight's claims use too). Init is cleared once it has run, which is
  how `ModActor_ClaimUnique` knows an older copy; Destroy runs for any actor whose Init ran, one killed in it included.
- **How Link came in** is the game's `gSaveContext.respawnFlag`, which `Play_Init` clears once the scene's actors are
  set up: the kit's scene start reads it before. 0 an ordinary way in (an owl statue's Soaring sets none); -6 a game
  over, or Soaring to a dungeon's entrance (its TOP respawn starts Link as from an owl, which is how they're told
  apart); 1, -1 and -5 void-outs (a fall, a crush or a floor that voids, a Wallmaster; -5 also a warp tag); -2 a fall
  into an exit, a whirlpool, the blue warp out; -4 the dawn and the scarecrow's skip to it, -8 his skip to dusk, 2 the
  end of Double Time; 4 out of a grotto; -3 a warp song and -7 out of Sakon's Hideout. After a game over or a void-out
  the entrance's spawn is always 0.
- **What a frozen boss can't see.** Every actor without `ACTOR_FLAG_UPDATE_DURING_OCARINA` freezes while Link plays, and
  the BOSS category while he talks or is dead (but the actor he talks to). A song is handed to the scene as
  `OCARINA_MODE_EVENT` with `lastPlayedSong`, for a few frames; the Song of Time, Double Time, Inverted Time and Soaring
  never are, and the Elegy only in Ikana (Player makes its shell from the same, and taking the kit's note changes
  nothing of it). The row notes each playing as it's handed over (a song held over several frames is one), a talk's
  actor by its id and its last four texts, and the end of `Play_InCsMode`. The second boss's Song of Storms is taken by
  his encounter line, from the kit's `frameWorld`: the frame it's played, or, played in a time stop, the frame time
  moves again (a note ages only while time moves).
- **Conditions.** The half-day bit is the game's own (`Actor_InitHalfDaysBit`: `CURRENT_DAY` is the day mod 5, and the
  night counts until 6:00); the final hours are day 3, 0:00 to 5:59 (`Environment_IsFinalHours`). A cutscene's scene
  layer (`gSaveContext.sceneLayer` above 0) comes with a blue warp out and many story exits, for the whole visit. The
  room is `curRoom` only once a room change is over (`prevRoom` -1, nothing loading): while Link stands in a loading
  hall it's the room he's walking towards. A game over turns Link human and unmasked (the Deku Mask owned), so his
  form and mask are asked only to begin a story, never to bring a reached stage back.
- **The encounters.** The old scene keeps updating through its fade-out, and on its last frame the transition is already
  off with the game state stopping (`play->state.running` false), so a spawn waits for both, as the dispatcher's
  onSceneSettled does, and for no room loading, no game over and Link alive (Player updates while he's dead). An
  encounter's boss keeps `HALFDAYBIT_ALL`: a boss with fewer half-days is killed at the next room load or dawn or dusk
  (`Actor_KillAllOnHalfDayChange`); a boss that keeps hours leaves by itself. A boss already there is taken by its id
  alone (`ModActor_Find(id, -1)`): a boss is one of a kind (`ModActor_ClaimUnique`), and its params are what it was
  spawned as, which its story may have moved on from (the first boss's flyer carries on into the lower arena). A line's
  `story` (`ModBossEncounter.story`, 0 for its own actor) names the boss whose stage and flags its condition asks and
  whose spot `MODBOSS_AT_SPOT` is: what's left of a boss can be a small actor of its own on his story (the first boss's
  statue, `Obj_First_Statue`, on `ACTOR_BOSS_FIRST`'s stage and spot). A `SONG` line takes its song where its condition
  holds before asking whether its boss is there, and takes its boss's `ModBossFight_TakeRematch` (a summoned boss's
  summoner brings it back), asking no condition for that: either makes the boss due (`ModBossEncState.due`), brought in
  over the next frames until it comes or 30 have gone (`ENC_TRIES`: the frames it waits for a boss to make way and the
  spawns the game refuses for memory alike), never kept past that and never spent on a refused spawn; spent at once only
  when it can't come (it's there, or another fight is on: the error sound). `MODBOSS_AT_ACROSS` is the far side of `pos`
  from Link, `radius` out across the ground, `pos.y` above him, a quarter turn from the way out; `MODBOSS_AT_SPOT` is
  the boss's spot (`ModBossSave_SetSpot`). Its users (Wave 4.4b): the first boss's stages (five lines: the town `ALWAYS`
  at Link, the bay's camp and the lower arena's spot on the ground, the flyer `ACROSS` Clock Town, the statue at its
  spot (its own actor, on his story), each one stage of his on any layer) and the second boss's summon (a `SONG` line,
  the Song of Storms in Termina Field on any layer with the Fierce Deity's Mask, at Link, `NOT_IN_FIGHT`). Until then
  their modules' rows spawned them on a scene's first frames, in its fade-in and in stopped time; now they come once the
  way in is over and time moves.
- **Giving way.** A boss that waits where another can come (the third boss at the front of the march, the second boss's
  storm summoned beside him) leaves while it must (`ModBoss_GiveWay` from its waiting state: `ModBoss_MustGiveWay`,
  another boss's fight, another of the boss list that fights or an actor of a boss's size, `MOD_ACTOR_BOSS_SIZED`), and
  its line, `ALWAYS` with `MODBOSS_ENC_GIVES_WAY`, asks the same before it brings it back, with no cutscene or text on
  (`ModLink_CanAct`'s `NO_CUTSCENE | NO_TEXT`, and no camera cutscene of the game's). What it gave way to counts while
  it's listed, killed that frame too: its overlay is freed only as it's taken out of the lists, so the boss comes back
  into the memory it gave back, never beside it. Both sides ask the one query, so it never comes and goes frame after
  frame.
- **Making way.** Giving way from its own update is too late for a boss that's brought in: the newcomer's `Actor_Spawn`
  would run beside the waiting boss's overlay and looks (the final review's: the second boss's 151 KB beside the third
  boss's colossus and the companion found no room, and the Song of Storms was spent). So whatever brings a boss in makes
  way first (`ModBoss_MakeWay(play, id)`, asked by `ModBoss_Spawn` with `MODBOSS_SPAWN_BOSS`, which every encounter line
  of a boss's own passes: no `story`, not one that gives way itself, so never the first boss's statue or the third
  boss's head): every boss waiting in the scene on a `MODBOSS_ENC_GIVES_WAY` line (its condition holding, never the
  fight's own boss) leaves (from the kit's `frameWorld`, in Player's update: frozen bosses too, as Link at the ocarina
  freezes them), and the spawn is refused until none is listed. Killed there, before its turn in the actor pass, a boss
  drawn last frame would be destroyed at once (its looks freed) while the RCP may still read the frame that drew it (the
  game keeps such an actor listed one frame more, but runs its Destroy): so it's hidden first (`draw` NULL) and killed
  the next frame, undrawn, destroyed and taken out of the lists together. The newcomer comes two frames after the song,
  into the memory given back. Meanwhile `ModBoss_MustGiveWay` counts the boss on its way in (asked this frame or the
  last: it lapses by itself), so the one that gave way isn't brought back in between. The truck's tune summons the first
  boss the same way (a refusal there is the tune falling flat: play it again).
- **Triggers.** A room's switch flags 0x60-0x7F and its temporary clear are wiped at every room change; FloorType is
  unnamed, so a trigger on what Link stands on asks the surface's material (`SurfaceType_GetMaterial`).
- **ModBossSave.** SESSION is RAM, cleared by the row's `onCycleReset` (the Song of Time, a moon crash, a file loaded)
  and by the boot. CYCLE and FOREVER are `modSave` bytes (`bossStage`, `bossCycle`, `bossForever`, a byte per line;
  lines from `MODBOSS_SAVE_FIRST` on in their `More` arrays, taken from `unused` when the caverns' five bosses filled
  the first eight, every byte reached through `ModBossSave_Byte`): saved by normal and owl saves alike, read back with
  the file; the row's `onCycleReset` clears the CYCLE ones, at the start of `Sram_SaveEndOfCycle`, before the Song of
  Time's save is written (a file loaded then reads its own over them). A moon crash reads the file back from its last
  save, so FOREVER flags set in that cycle go, as the game's own do. Every file has zeros there, so the bytes needed no
  migration (`MOD_SAVE_VERSION` stays). The first boss's stage (`ModTruckFirstStage`) is his line's, kept for the
  session: the same RAM byte's lifetime it had in `gModTruck` (cleared at the same dispatcher point, read and written at
  the same places). A line's spot (`ModBossSave_SetSpot`) is SESSION only, whatever its stage's keep (RAM: there's no
  room for it in `modSave`): the first boss's is his statue's, set as the finale leaves it standing, and his stage
  STATUE_GONE (once Link has spoken to it) is what was `gModTruck.statueGone`, the same lifetime.

## The boss kit's rooms, seals and rewards

A fight in a room of a dungeon or a building, and the rewards anywhere, are the boss kit's (`src/mod_boss_room.h`,
`src/code/z_mod_boss_room.c`, dispatcher row `boss_room`, included by `mod_boss.h`; docs/boss-kit.md, "A fight in a
room"). A boss calls all of it from its own update and draw, so a time stop freezes it; the row only forgets, at a scene
start, the exits a seal cleared and the holds on a room's clear (the scene's collision is read in again and the actor
lists cleared then, so nothing of them outlives the scene anyway). What it rests on:

- **Rooms.** `Room_RequestNewRoom` makes the requested room `curRoom` (the one it was, `prevRoom`) while it's still
  loading, and a loading hall (`En_Holl`) swaps the two back and forth while Link stands in it; `Room_FinishRoomChange`
  drops `prevRoom` and kills every actor of neither room (room -1 lives on). So `curRoom` says where Link is only when
  nothing's loading and `prevRoom` is -1 (`ModRoom_Settled`, Player's own test; Big Slime waits for it before its
  intro). `curRoom` is -1 only before the scene's first room is asked for, inside `Play_Init`. The kit's other room
  tests (the fight's, `MODCOND_ROOM`, the encounters', `MOD_TRIGGER_ROOM`) ask it too.
- **Doorways.** A room's doors, halls and holes are the scene's transition actors (`play->transitionActors`): each
  line's two sides are rooms, side 0 at the actor's local z < 0 (above, for a hole), its id negative while it's
  spawned, its actor's params carrying its line (`DOOR_GET_TRANSITION_ID`), so the kit finds the actor again each
  frame rather than keeping a pointer. Grotto holes (`Door_Ana`) are the room's own actors, spawned one by one after
  whatever comes before them in its list: the kit looks for them once the rooms are settled. A hall acts on Link 200 out
  (100 for a see-through one), a hole within 120 across and 200 up or down, a door within 20 across and 50 deep.
- **The seal.** Only `Actor_UpdateActor` reads an actor's freeze timer, and it skips the update while it counts down: a
  door held so never offers itself (Player sets his door from what a door offered, every frame), a hall or hole never
  asks for a room. A time stop raises every freeze timer but the doors' to 2 at least, so a held door stays shut in
  stopped time too. Never the door Link is going through (its own update opens it), one still sliding (it would stay
  open), or a hole that blacks the screen out as Link drops through (only it takes the black off). An exit is a 5-bit
  index in a floor's surface type, read only through `SurfaceType_GetSceneExitIndex`: the seal clears the bits of every
  surface type the scene's floors use, keeping them to put back. An indoors room (`ROOM_TYPE_INDOORS`) blocks Link's
  jump, roll and do-action attack and caps his run (`func_80123140` reads it again); the scene's restrictions are read
  every frame. Doors are never spawned at run time: only what the room has is sealed.
- **The room's clear.** `Actor_RemoveFromCategory` sets a room's temp clear when the last ENEMY of `curRoom` goes, and
  nothing else reads the enemies' count but it and `Actor_AddToCategory` (the lists are walked by their links). So one
  enemy more counted holds the clear off whatever dies and in whatever order; the actor context is cleared at every
  scene start. Room-clear shutters (`Door_Shutter` type 1) open on the clear or the temp clear with a cutscene of the
  game's cutscene manager, which knows nothing of the kit's manual ones, and hand the music back
  (`Audio_RestorePrevBgm`) as they finish; room-clear chests rise on the temp clear; both keep it for the cycle. So the
  kit's clear waits until no cutscene is on, and a boss ends its theme first. The game's mini-bosses (Gekko, Big Slime,
  `ACTORCAT_BOSS`) set the clear themselves when they die, and kill themselves in Init in a cleared room.
- **Spawning into a room.** `Actor_Spawn` refuses an ENEMY when `curRoom` is cleared for the cycle (only `Boss_05` is let
  through), and runs the actor's Init inside it when its object is in: lifting the clear round the call lets both
  through. An actor spawned as another's child gets its room and becomes its `child`, and many of the game's enemies
  read their parent as one of their own kind: the kit never parents an add. Its room is set after the spawn.
- **Objects.** The scene's object list has 35 slots; a room's own objects are added at its end, and the next free space
  is always the next slot's segment. The kit adds one there the same way (`func_8012F73C`) and the game loads it in the
  background (`Object_UpdateEntries`); an actor spawned with it waits for it to start. A room change rebuilds the list
  from the first object that differs, so the kit's is thrown out (and every actor using it is killed): it's asked again.
- **Rewards.** `Item_B_Heart` needs `OBJECT_GI_HEARTS` and uses the scene's collectible flag 0x1F, which only the four
  lairs keep through the Song of Time: elsewhere the kit draws the heart (its two display lists, on segment 6) and the
  boss offers `GI_HEART_CONTAINER` (`Actor_OfferGetItem` measures from the giver; Player makes the giver's parent
  himself when he takes it, which the kit takes off again: a time stop leaves an actor parented to Link unfrozen).
  `Door_Warp1` (type 1, `OBJECT_WARP1`) does the lairs' whole flow in a lair; elsewhere it takes Link by its exit byte
  (0xFF: back to where he came in) and writes its exit every frame once it has him, so a different entrance is written
  over it every frame. It holds Link with no test for Epona or a vehicle: the kit freezes it while he's on one.
  `Actor_OfferGetItem` does nothing while a cutscene or a door has Link; an item offered is re-offered every frame
  (Player forgets the offer each frame). Its Destroy wipes the light's offsets (a boss's tinted sky).

## Engine pitfalls

The ones every boss and item meets, each confirmed against the decomp. File references are under `decomp/` unless
they start with `src/`.

*The line numbers are where each was confirmed, and drift as the decomp changes: look for the function or the code
near them.*

Actors and rooms:

- An actor belongs to the room it was spawned in and dies when Link has moved two rooms away; room -1 is exempt
  (`src/code/z_actor.c:3306-3332`, `:3582-3589`).
- While a room loads, or Link stands by a loading hall, `curRoom` can be the other room (`src/code/z_room.c:576-604`,
  `ovl_En_Holl/z_en_holl.c:138-144`).
- `Actor_Spawn` returns NULL at 255 actors, with no object slot, for an `ENEMY` in a cleared room, or out of memory
  (`src/code/z_actor.c:3534-3557`).
- An actor whose object isn't loaded is killed every frame: mod bosses use `GAMEPLAY_KEEP` (`z_actor.c:2645-2646`).
- Init runs inside `Actor_Spawn`, even in stopped time: keep Init passive (`z_actor.c:1197-1201`).
- Destroy runs for an actor that killed itself in Init: release only what this instance took (`z_actor.c:1205-1210`).
- At teardown, categories are deleted in order and Player last; check `play->state.running` before touching others
  (`z_actor.c:3366-3384`, `src/code/z_play.c:712-723`).
- Without both culling-disabled flags an off-screen actor doesn't update at all (`z_actor.c:2734-2741`).
- Removing the last `ENEMY` clears the room, and a shutter opening then calls `Audio_RestorePrevBgm`
  (`z_actor.c:3449-3452`, `ovl_Door_Shutter/z_door_shutter.c:527-547`).
- Never spawn doors or loading halls at run time: their index into the transition list breaks
  (`z_door_shutter.c:252-260`).
- Actor_Draw's matrix isn't what every actor draws with: many of the game's people rebuild a limb's from nothing
  (`MTXMODE_NEW`, after `SubS_UpdateLimb`), so `actor->scale` or a matrix pushed before the draw leaves their heads as
  they were (`ovl_En_Ah/z_en_ah.c:624`, `:634`, `ovl_En_Pm/z_en_pm.c:2015`, and Gorman's, the Gorons', Tab's and
  Madame Aroma's). To draw an actor another shape, a `drawActor` row with `ModActor_ReshapeBegin` and `_End` (the
  view's projection, which every vertex goes through: "Squashed flat"), never its scale.

Freezes and timing:

- Bosses freeze while Link talks, holds up an item, transforms or dies; everything without
  `ACTOR_FLAG_UPDATE_DURING_OCARINA` freezes while he plays (`z_actor.c:2691-2721`, `:2750-2754`).
- Player updates before bosses, so what a boss does to Link takes effect next frame (`z_actor.c:2762-2772`).
- Gameplay runs at 20 frames a second; a title card lasts about 89 frames (`z_play.c:737`, `z_actor.c:914-939`).
- The finishing blow holds the whole game for 4 frames and overwrites screen fills (`z_actor.c:3911-3914`,
  `z_play.c:987-1013`).
- Never use `freezeTimer` for a stun or ice: a time stop tops it up (`z_actor.c:2663`).
- HUD timers, quakes, title cards and `Effect_UpdateAll` keep running in stopped time; only `EffectSs` is gated
  (`src/code/z_parameter.c:5690-5697`, `src/code/z_camera.c:7490`, `z_play.c:1007-1010`).
- The clock runs through fights: dawn reloads the scene, and `Environment_StopTime` is one ownerless latch
  (`ovl_En_Test4/z_en_test4.c:441-471`, `src/code/z_kankyo.c:3333-3343`).

Link:

- Knockback requests are read only while Link has no parent and are cleared every frame; kinds 3 and 4 ignore
  invincibility (`ovl_player_actor/z_player.c:12689-12690`, `:12808`, `:6106-6116`).
- A cutscene hold begins only when Link's action accepts it: not mid-air, on a ledge, held or on Epona
  (`z_player.c:12718-12737`, `:16966-16970`).
- Any manual cutscene makes Player hold himself with halted actors (`z_player.c:12703-12717`).
- Fire on Deku or Zora Link and ice on Zora Link are a void-out that reloads the scene (`z_player.c:5976-5994`).
- A void-out can't be undone once Player commits to it (`z_player.c:6533-6567`).
- Deleting an actor doesn't clear Link's parent: release a grab in Destroy (`z_actor.c:3698-3730`).
- A negative invincibility timer (the Stone Guard) bounces every collider hit but `DMG_UNBLOCKABLE`
  (`src/overlays/actors/ovl_En_Mask_Disguise/z_en_mask_disguise.c:1004-1010`, `z_player.c:6117-6146`).
- Chateau Romani makes every magic cost zero (`z_parameter.c:3539-3552`).

Collision and damage:

- A damage table's low nibble is a multiplier index (0, 1, 2, 0.5, 0.25, 3, 4), not damage
  (`src/code/z_collision_check.c:53-81`).
- Damage is actor-wide and reset after every update and while frozen: read hits before `CollisionCheck_SetAC`
  (`z_collision_check.c:1225-1246`, `:3474-3520`, `z_actor.c:2653`, `:2684`).
- Per frame the game takes 50 AT, 60 AC and 50 OC colliders and drops the rest silently
  (`include/z64collision_check.h:292-296`).
- Floor raycasts have no distance limit and return the highest floor below the probe: from far above they land on
  roofs (`src/code/z_bgcheck.c:1683-1740`).
- Collision is scene-wide, but water boxes count only in Link's room and are infinitely deep
  (`src/code/z_scene.c:197-219`, `z_bgcheck.c:4371-4440`).

Cameras, screen and sound:

- There are three sub-cameras; `Play_CreateSubCamera` can return none, `func_80169AFC` clears them all, and
  `Play_SetCameraFov` doesn't check (`z_play.c:1617-1636`, `:1738-1743`, `:1776-1786`).
- Four quake slots, the one with least time left evicted (`src/code/z_quake.c:40`, `:155-213`).
- A title card's texture is read every frame from wherever it lives, in two TMEM loads (`z_actor.c:914-1000`,
  `:3457-3477`).
- Text boxes close on B and C-up: in-fight lines end in `FADE`; text is gone when `msgMode == MSGMODE_NONE`
  (`src/code/z_message.c:224-244`, `:3703-3706`).
- The game's warp songs read `interfaceCtx.restrictions` when the song closes, and the bytes are re-read only at scene
  start (`include/z64interface.h:246-259`, `z_message.c:5781-5925`, `z_parameter.c:2455-2478`).
- `Audio_PlayBgm_StorePrevBgm` stores the current music only if it isn't `SEQ_FLAG_RESTORE`, and
  `Audio_RestorePrevBgm` acts only on a RESTORE theme (`src/audio/code_8019AF00.c:5480-5515`).
- 100 soft-sprite effects and 16 sound sources, shared with the game; display lists are fixed and an overrun drops the
  frame (`z_play.c:2186`, `include/z64sound_source.h:17`, `include/gfx.h:30-41`).
- The interface (and the kit's HUD draw) runs while paused, when the Player overlay is evicted (`z_play.c:1094-1099`,
  `src/code/z_kaleido_scope_call.c:58-65`).

## Places: the scene additions table

*The rules for adding one (what it's built on, and what it never does) are adding-things.md, "A dungeon change"; this
section is how it works.*

A room of the game's is changed at run time, never in its files: the ROM's scene and room data isn't the mod's to ship.
`sPlaceLines` (`src/code/z_mod_place.c`, `src/mod_place.h`; dispatcher row `place`) is one line per change, each under
a `ModCond` (the scene, with `MODCOND_VARIANTS` its variants too; its layer, `MODCOND_ANY_LAYER` for the
cutscene layers; half-days, time, flags, an item, Link's form and mask, his spawn):

| Kind | What it does | When it's asked |
| --- | --- | --- |
| `MODPLACE_ADD` | An actor put into the room (`MODPLACE_ALL_ROOMS`: kept through the scene's rooms; `MODPLACE_NOT_ENEMY`: an enemy whose death doesn't clear the room) | At each pass over the room's actors |
| `MODPLACE_SKIP` | An entry of the room's own list left out | At each pass |
| `MODPLACE_REPLACE` | An entry's actor, params and place changed (its rotation and half-days kept) | At each pass |
| `MODPLACE_DOOR` | A door out of the scene (the game's framed door) with its own exit, from 0x40 (`MODPLACE_WAY_BACK`: going through it marks the way back) | At each pass |
| `MODPLACE_EXIT` | One of the scene's exits sent to another entrance (`MODPLACE_ARRIVE`: Link landed at a spot of the line's there) | Every frame |
| `MODPLACE_TRANSITION` | A door between rooms given new params (its low 10 bits: a lock, a switch flag, a shutter's kind), or left out (`MODPLACE_LEAVE_OUT`) | Once, at the scene's start |
| `MODPLACE_DROP` | An enemy of the room's beaten (its health 0, then gone) drops one of the mod's items where it fell: `En_Mod_Pickup`, its params a row of the pickup's table | Every frame |
| `MODPLACE_GROTTO` | The room's grotto holes (`Door_Ana`, every kind) that lead into the game's grottos lead into a scene of the mod's instead, and Link comes back out of the hole he fell through (the caverns' way in) | The frame his fall's scene change begins |

Lines that aren't the mod's own come in through `ModPlace_AddLines(lines)`, a table ended by a `MODPLACE_NONE` line
that a module registers for the scene being entered, from its `onSceneStart` row (before the place module's) and
asked after `sPlaceLines`, by the same rules (the Zelda maker's runtime turns a project's records into them:
`maker/README.md`). `NULL` takes it away.

A line names one of the room's own entries by its actor and its exact place, never its index (indices differ between
layers, and mean nothing to a reader). `tools/kit.py room <SCENE> [room]` prints both, with each entry's rotation,
params and half-days, the doors between rooms and the exits the floors and actors name, read from the user's own
extracted ROM through `tools/scenekit.py` (shared with the map survey) and printed as numbers only; with `--at x,z`
(or `x,y,z`) it reads the ground there as the boss kit does (`Collision.ground_at`, mirroring
`ModBoss_ClassifyGround`: each floor's kind and flags, safe or not, its material and exit, the water box over it by
room, the ceiling and, with a y, the walls near it and a `--pos` for the line), the scene's static collision only (no
actor's platform, water boxes as the file has them). Its Flags block (`--flags` prints only it) names the switch,
chest and collectible flags the scene's actors name, read through the decomp's own header macros
(`scenekit.flag_decoders`, with `FLAG_PARAMS_BY_HAND` for the few actors that write theirs another way: every actor that calls
`Flags_*Switch` is one or the other, `tools/test_flags.py`), who names each by room, the free switch flags by range
(0x00-0x3F kept for the cycle, 0x40-0x5F for the visit, 0x60-0x7F cleared with the room) and the free chest flags,
and the actors it couldn't decode, so it never claims more than it knows; an actor that names a flag only in some of
its types is counted in all of them (the safe side). A line whose actor takes a switch flag (a solid piece's, an
enemy's `MODENEMY_STAY_SWITCH`) that the scene's own actors name gets a note from `tools/check_places.py` and
`new-place`, never an error: a gate opened by the room's own switch shares it on purpose. `tools/kit.py new-place` writes a line, `tools/kit.py list places` lists them, `tools/check_places.py` checks them.

What it rests on:

- **The scene file is read once a visit, a room's every time it loads.** `Play_SpawnScene` reads the scene's file into
  RAM and runs its header (its exit list, `play->setupExitList`, a pointer with no length; its transition actors, the
  doors and halls between rooms), then `Actor_InitContext` runs `onSceneStart` before Link and the first room's actors
  are spawned. Every room load (`Room_RequestNewRoom`) reads the room's file again into one of two buffers, and its
  header's actor list sets `play->setupActorList`, a positive `numSetupActors` and a zero `actorCtx.halfDaysBit`. So an
  edit of a room's list lasts until the room is left, and one of the scene's until the scene is (a void-out, a game
  over and the Song of Time read it again).
- **The pass.** `Actor_SpawnSetupActors`, first thing in `Actor_UpdateAll` every frame (in stopped time too), works
  only while `numSetupActors > 0`: it spawns each entry whose half-days (`(rot.x & 7) << 7 | (rot.z & 0x7F)`, 0 for
  all) are on now and weren't before, then negates the count. En_Test4 negates it back at each dawn and dusk, and the
  next pass kills the actors whose half-days have ended and spawns those whose have begun; but only in a scene whose
  clock has the day-turning cutscene to do it in (`EnTest4_HandleCutscene`): with none (a scene of the mod's own, the
  trial's field and dungeon among them, as place-kinds-played found), the dusk shows its title and nothing is passed
  over, so there a line's condition is asked only as a room loads. The patch's one line,
  `ModHooks_RoomActors(play)`, is at its top, before that test; the dispatcher calls the rows' `onRoomActors` when the
  count is positive (a load: the half-day before is 0; a dawn or dusk: it's the one before) or when the room's segment
  or number has changed with no list (a room with none of its own: the game makes no pass for it, and its count is
  still the room before's, negative). Otherwise it returns at once.
- **Leaving out and replacing.** A SKIP gives its entry half-days that miss the coming one (`HALFDAYBIT_ALL & ~halfDay`,
  never 0), so the game's loop passes it by; a REPLACE gives it a new id (keeping its rotation's format bits), params
  and place. Both in the room's RAM copy, so the game's own spawn, and its hooks (`ModNpcKills_*`), see the edited
  entry; the fruit tree's and the NPC kills' searches of the list see it too. The
  module keeps each edit's entry as it was (at most 16 a load) and puts them all back at the next pass of the same load
  before it asks the lines again; a load forgets the last load's edits without putting them back (its data is new, in
  a buffer the next load may share). A SKIP that has stopped holding at a dawn or dusk is spawned by the module when
  its half-days were on before and still are (the game's loop takes such an entry as up already). A line that starts
  holding at a dawn or dusk changes only what comes on then: what's up already stays up, as the game's own entries
  do. At a dawn in a room with no list, the game's pass is over the room before's list (its count negated back), which
  the module leaves alone.
- **Adding.** An ADD or a DOOR is spawned by the game's rule (on now, not before) with its line's half-days as its
  actor's own, so the next pass that ends them takes it away as it would one of the room's; one already there (kept
  through the rooms, or up since the last pass: the same actor at the same home) isn't spawned again. Its object is
  asked for first (`ModObject_Request`): `Actor_Spawn` needs only the object's slot, and the actor's Init waits for
  the object to load (`Actor_UpdateActor`), so it's spawned at once; the next room's object list drops the object, and
  the actor with it. A REPLACE's object is asked for the same way before the game's loop spawns it.
- **Exits.** In a scene with an EXIT or DOOR line, `onSceneStart` copies the scene's first 0x40 exits into the module's
  own list (past the end of a shorter list it reads the scene file's other data, which no exit names but a
  threshold's new exit, 0x12, whose EXIT line holds wherever its pad is: floors name 5 bits; `check_places.py` checks the actors of a scene with a DOOR or EXIT line by their type, `scenekit.EXIT_PARAMS`,
  with the user's ROM extracted, and `kit.py room --all` every scene's), puts each DOOR's exit above them, and points
  `play->setupExitList` at it. Every `frameInput` (before Player's update, where Link takes an exit; in stopped time
  too) it checks the pointer is still its own and writes each EXIT's entrance, or the scene's own when its line
  doesn't hold. Every reader of the list (Player's `func_808354A4`, the loading halls, grottos, blue warps and a dozen
  actors) reads it by index, so the copy is the same list below 0x40.
- **A door out of the scene.** A DOOR is `ACTOR_EN_DOOR` with `ENDOOR_PARAMS_FRAMED(ENDOOR_FRAMED_FRAME)`, spawned with
  its raw x and z rotations its exit plus one: Player opens it and, at the animation's frame 15, takes the exit of the
  side he opened it from (`Player_Action_36`). A framed door never reads the transition list (Player leaves it out
  too), brings its own frame's collision and falls back to gameplay_keep's door anywhere. With `MODPLACE_WAY_BACK`,
  the frame Player takes its exit (`post`, the transition just started, the next entrance the door's, Link at it), the
  module puts Link's way back in `respawn[RESPAWN_MODE_UNK_3]` as a grotto does (`Play_SetRespawnData`: the scene, the
  room, a spot in front of the door on his side facing out, a start that walks him out, the room's temporary flags);
  the scene it leads to takes him back with an exit 0xFFFF, whose white fade the module turns black the frame he takes
  it. A grotto gone into since marks its own way back (the module tells by the spot). The respawn data isn't saved: a
  scene a way back leads to keeps no owl statue, and no grotto but the scene-exit kind (checked: `Scene.check` and
  `tools/check_scenes.py` refuse either, in its rooms or put in by a place line, `scenekit.RESPAWN_WRITERS`). As the
  scene he lands in starts (respawn flag 4, Link not spawned yet), the module makes its way in and its game over's point
  (`respawn[RESPAWN_MODE_DOWN]`, `_TOP`) where he lands: Player_Init leaves both alone on that flag, and they'd still be
  the scene he left's, so a void-out or a game over there took him back in (the trial route's way back checks both).
  A game that begins in such a scene, Link come in by no door (the Zelda maker's projects), has its way back marked as a
  door's by `ModPlace_MarkWayOut(entrance, room, &pos, facing)`, from an `onSceneEnter` row before the scene is entered.
- **A round trip.** A flashback (docs/adding-things.md, "A flashback") takes Link to another scene and back to the
  very spot he left, through the same respawn data. `ModPlace_MarkReturn(play)`, in the scene he leaves before its
  `ModScene_Go`, writes `respawn[RESPAWN_MODE_UNK_3]` as the way back does (the entrance, the room, his own spot and
  facing, standing: `PLAYER_START_MODE_B`) and drops a way back pending there; `ModPlace_GoReturn(play, transIn,
  transOut, musicFade)`, in the other scene, is `ModScene_Go` to that entrance with respawn flag 4 and the landing,
  so the scene's start makes the spot his way in and game over's point (false while a change is on: called every
  frame until true). Mark overwrites the way back, so it's called only in a scene no way back leads into: an actor
  whose code calls it is a respawn writer (`scenekit.RESPAWN_WRITERS`, read from the overlays), refused in a scene
  whose way out is the way back as a grotto is. Only `z_mod_place.c` writes `RESPAWN_MODE_UNK_3`, and a file that
  calls Go asks `ModScene_Arrived` of a mailbox bit that a file calling Mark carries (`tools/check_kit_calls.py`):
  whoever goes back was sent by whoever marked.
- **An exit to a spot of its own.** An EXIT with `MODPLACE_ARRIVE` lands Link at its `pos`, facing its `rot.y`, in the
  room its `params` name, of the scene its entrance leads into, with no spawn of that scene's: the frame he takes the
  exit (`post`, the next entrance the line's, no respawn under way) the module sets `respawn[RESPAWN_MODE_UNK_3]` there
  (standing, no temporary flags) and respawn flag 4, as the way back does, and the scene's start makes it his way in
  and game over's point. The scene's spawn 0 is its header (a `MODCOND_SPAWN` condition sees 0) and the boss kit
  reads the arrival as a grotto's exit. The module knows the line by where Link goes, so no other line of its scene
  leads there, and never into a scene of the mod's own (it has spawns of its own); with the ROM, the spot is in a room
  of that scene on flat, dry floor of no exit, no wall within 30 (`check_places.py`, `scenekit.arrive_errors`).
  `tools/kit.py new-place exit ... --arrive x,y,z --arrive-room N --arrive-yaw D` writes one.
- **A grotto hole sent elsewhere.** A GROTTO line takes the room's grotto holes (room -1: the scene's) away from the
  game's grottos, `SCENE_KAKUSIANA`. A hole (`Door_Ana`) sets the next entrance as it takes Link (its grotto kinds by
  its own table, writing his way back as it does: `respawn[RESPAWN_MODE_UNK_3]`, where he stood at the hole's height,
  facing its home's yaw, his grotto start; its scene-exit kind by the scene's exit list, writing none), and Player's
  fall (`Player_Action_77`) starts the scene change some frames later. That frame (`post`, the trigger just started)
  the module asks whether the next entrance's scene is the grottos' and a hole is under Link (within 40, its x and z:
  the hole holds him within 20), then the scene's GROTTO lines in order: the first that holds for the hole's room
  sends the change to its entrance (`ModScene_RedirectStart`, the fall's black fade and silence kept) and, for the
  scene-exit kind, marks the way back as the grotto kinds do. The scene it leads into is one of the mod's whose way out
  is the way back (`tools/check_scenes.py`), whose exit 0xFFFF springs Link back out of the hole by the game's own
  white fade. It never keys on the grottos' scene id: the Lens of Truth's cave and Deku Palace's tunnels are rooms of
  `SCENE_KAKUSIANA` walked into by a floor's exit, and stay the game's, as a hole to anywhere else does (the Deku
  Playground's). A GROTTO holds on every layer (`MODCOND_ANY_LAYER`, checked) and, with the ROM, its room has a hole
  into the grottos (`scenekit.grotto_holes`, reading each hole's way as `DoorAna_WaitOpen` does). `tools/kit.py
  new-place grotto <SCENE_X> --to MOD_<SCENE>,<SPAWN> [--variants]` writes one, the spawn by its name.
- **Doors between rooms.** A TRANSITION rewrites the low 10 bits of a transition actor's params in the scene's RAM
  copy at `onSceneStart`, before the first room's doors are spawned (the high bits are its index, given at its spawn),
  or makes its id negative, which `Actor_SpawnTransitionActors` takes as spawned already: nothing spawns it, so nothing
  gives it back. Never its rooms: the room buffer was sized at the scene's start for the pairs the list joins. Link
  isn't spawned when it's asked, so its condition can't ask what he wears. The pause map keeps its own copy of the
  list, and `ModBossRoom_Init` counts a door left out as a doorway of the room.
- **A drop.** A scene's one DROP line is kept at `onSceneStart`, and `frameInput` (every frame, before its exits;
  in stopped time too) watches it (its state `gModPlaceDrop`, `mod_place.h`'s `ModPlaceDrop`, which the play test
  reads). While its condition holds it looks for its enemy, the live actor of its id whose
  home is the line's place exactly (its room entry's, or an ADD line's: of several of one kind only that one drops), its
  Init run; once its health is 0 (beaten: an enemy of the game's keeps 0 through its death until it kills itself) it
  keeps where it was each frame (`ModActor_Alive`), and once it's gone it spawns the line's `newId` with its params
  there (`ModActor_Spawn`), as soon as the actors' heap has room for it (`ModBoss_RoomForActor`, with the margin kept;
  asked again each frame until then, while the condition holds). An enemy that leaves unbeaten (Takkuri flying off
  with what he stole: `Actor_Kill` with health above 0) is never watched, so drops nothing; frozen in a time stop, it
  isn't beaten either, and a drop spawned in stopped time is frozen at once. What it drops is the kit's pickup,
  `En_Mod_Pickup` (`src/overlays/actors/ovl_En_Mod_Pickup/`): its params a row of its table (`sRows`: the item, its
  "got it" box, a quest and the step its taking moves it on to), gone at once in its Init if Link has the item; it
  hops as it lands, turns, and is drawn as the item's icon (`ModGive_DrawIcon`, from the ROM: no model), and Link
  walking into it (within 45, 60 up or down, ready and with a side cutscene free) is held up with it by the give kit
  (`ModGive_Begin`: the item given as the hold begins; at once where he can't be held), then the quest moves on
  (`ModQuest_Advance`). Fallen where there's no floor, it's lost after two seconds: the line still holds, so the next
  beating drops it again. `tools/kit.py new-place drop` writes a line and its row (its name in the pickup's header,
  the line's params); `check_places.py` checks the enemy's category, the row, its `MODCOND_NOT_ITEM` and one line a
  scene.
- **What no line names changes nothing.** With no line for the scene, `onSceneStart` finds none (no exits taken, no
  door changed), `onRoomActors` and `frameInput` return at their first test, and `post` touches the game only for a way
  back a door marked. With the table empty, as it ships, the dispatcher's new point only notes the room it saw.

Not possible this way: a new loading zone in a vanilla floor (its collision is the ROM's), a new spawn in a vanilla
scene's entrance list (an exit with `MODPLACE_ARRIVE` lands Link at any spot instead), a door joining different rooms (the room
buffer), and what a line's actor expects of the scene (a parent, a path, a cutscene, a switch flag another actor uses):
the line's author reads its source. What should appear when a switch is hit mid-visit is an event's actor, not a line.

## Puzzles and events: the kit's general names

The kit's triggers, flags, conditions, rooms, spawns, objects and rewards were always code-segment functions that take
an actor, not a boss, so they're defined under general names (`ModTrigger_Circle`, `ModFlag_Get`, `MOD_FLAG_SAVED`,
`ModCond_HalfDay`, `ModRoom_Seal`, `ModActor_Spawn`, `ModReward_Chest`...: `src/mod_boss_spawn.h`,
`src/mod_boss_room.h`, `src/mod_boss_rules.h`, the room kit), which a puzzle or an event uses through
`src/mod_event.h`. A boss reads them under its own names (`ModBossTrigger_Circle`, `ModBossFlag_Get`,
`ModBoss_SpawnChest`...: the table in [adding-things.md](adding-things.md#the-general-names-for-puzzles-and-events)),
the macros of `src/mod_boss_names.h` (one place, no code), so a boss's code reads as it always did and compiles to
the same object. The types are the exception: the structs keep their boss names (`ModBossTrigger`, `ModBossFlag`,
`ModBossCond`, `ModBossRoom`, `ModBossMinions`), and `mod_event.h`'s general names (`ModTrigger`, `ModFlag`,
`ModCond`, `ModRoom`, `ModSpawns`) are typedefs of them: IDO lays out a file's static `.bss` by how many typedefs come
before it, so making the general names the structs, with the boss names macros, would take typedefs out of every file
that includes `mod_event.h` or `mod_enemy.h` and move its statics, and the ROM wouldn't be the same. What's a boss's
alone keeps only its
`ModBoss` name. `tools/kit.py templates` writes a file that uses every general name
once (`mod_boss_names.h`'s lines and `mod_event.h`'s own), which check.sh compiles: a name that stops naming its piece
fails there.

The rules for building an event on them (an actor from `tools/kit.py new-actor --kind event`, the kit's general names,
never the boss kit's under their boss names; its saved state a place flag, never a week event bit or a latch of its
own) are adding-things.md, "A puzzle or event" and "The general names, for puzzles and events". Three things are an
event's own:

- **The side gate.** A cutscene that isn't a boss's must wait while a boss fight is on (`ModBoss_CanStartSideCutscene`:
  the bare gate, `ModBoss_CanStartCutscene`, and no fight), or it holds Link while the boss goes on attacking, and two
  cameras break each other. The boss kit's waits asked only the bare gate: a trigger's settle (`ModBossTrigger`'s
  "a cutscene could have started so many frames in a row") and a room's walk-in (`ModBossRoom`'s `entered`), and
  `ModBossCs_Begin` asks it again. Each of the two structs has a `side` byte: a trigger's in the padding after
  `settled` (it stays 64 bytes), a room's in what was the flames' s16 timer, now a u8 (it stays 676 bytes, and the
  flames' scroll repeats every 128 frames, so they flicker as before). Set (`ModTrigger_ForCutscene`, after the
  kind's setter that clears it; `ModRoom_Init`, after `ModBossRoom_Init` clears the room), the wait also asks
  `ModBoss_FightOn()`; a boss's are 0 and take the old path. An event's own `ModBossCs_Begin` comes after
  `ModEvent_CanStartCutscene` (the side gate) and a `ModBossCsGate`.
- **Place flags.** Only a few week event bits are left, so an event's saved state is a bit of the mod's save area,
  `modSave.placeFlags[16]` (at 0x19, from the end of `unused`; `modSave` stays 0x54 and every file has zeros there, so
  it needed no migration), named by a row of the save-flag registry's `PLACES` (`MOD_PLACE_FLAG_*`) and read and set
  as a `ModFlag` of the new kind `MOD_FLAG_SAVED` (`MODBOSS_FLAG_SAVED`; bit n is `placeFlags[n >> 3]`'s bit
  `n & 7`). Bits 0-63 are `keep` rows, 64-127 `cycle` rows (`MOD_PLACE_FLAGS_CYCLE_FIRST`): the boss kit's
  `onCycleReset` clears those whole bytes at the Song of Time, before the file is saved, as it clears the bosses'
  CYCLE saves; a moon crash takes back what the cycle set, as it does the game's own flags (the file is read in
  again). A place line's condition can need or refuse one too.
- **No boss's story.** `ModCond_Check(cond, play)` asks `ModBossCond_Check` for no boss (actor -1: stage 0, so what
  Link is and wears is always asked, and the BEATEN tests, which the general names leave out, would pass).

The event template (`tools/templates/event.c.in`, `kit.py new-actor --kind event`) puts them together: an unseen
actor placed by an ADD line, waiting on its switch flag through a `ModTrigger` on the side gate, a short `ModBossCs`
cutscene in which a chest appears (`ModReward_Chest`), and its place flag set. Its adds, in a "beat them all" room,
are a `ModSpawns` (`ModBossMinions`: each claimed, so the gathering, telekinesis and `ModBoss_ClearEnemies` leave
them alone; a claim lasts until the scene ends or a boss fight does). What it can't see while frozen (a song, a talk,
a cutscene's end) is the kit's notes, each taken once by the first to ask: an event and a boss waiting for the same
song race for it. Everything runs from its own update, so a time stop freezes it.

## Enemies: the kit's general names for fighting

The boss kit's fighting pieces (what hit it, its damage table, health, stuns, burns and ice, a body of parts, its blows
as colliders or without one, grabs, attacks chosen from a table and run as timelines, warnings, lobs, hazards, steering,
its ground kept, whom it aims at, the effects) were always code-segment functions that take an actor, not a boss.
They're defined under general names (`ModHurt_Read`, `ModHealth_TakeHit`, `ModStrike`, `gModDamageTable`,
`MOD_DMGEFF_FIRE`...: `src/mod_boss_combat.h`, `src/mod_boss_link.h`, `src/mod_boss_terrain.h`,
`src/mod_boss_rules.h`, `src/mod_boss_show.h` and the overlay kits), which an enemy uses through `src/mod_enemy.h`; a
boss reads them under its own (`ModBossHurt_Read`, `ModBossHealth_TakeHit`, `ModBoss_Strike`, `gModBossDamageTable`,
`MODBOSS_DMGEFF_FIRE`...: the table in [adding-things.md](adding-things.md#the-general-names-for-enemies)), the
macros of `src/mod_boss_names.h`. The structs keep their boss names (`ModBossHurt`, `ModBossHealth`...) and
`mod_enemy.h`'s general names for them are typedefs, as for events. `tools/kit.py templates` writes a file that uses
every name once, which check.sh compiles: a name that stops naming its piece fails there, and one written in a shape it
doesn't read (a typedef of the kit's struct, a `#define` of the kit's name or constant, a macro with arguments) fails
it before (as for `mod_event.h`).
`mod_enemy.h` includes `mod_event.h`: an enemy has
`ModFlag`, `ModActor_Spawn` and the rest too.

The rules for building an enemy on them (`tools/kit.py new-actor --kind enemy`, its health `ModHealth_InitEnemy`'s, its
death `ModEnemy_Die`, whether it stays dead a flag in its params) are adding-things.md, "An enemy". What's an enemy's
own:

- **Its health** counts damage, not blows, and its killing blow is never held back for a boss's cutscene:
  `ModHealth_InitEnemy` is `ModHealth_Init` with `holdBlow` and `countHits` off (a macro).
- **Its death is the game's**, at once, `ModEnemy_Die(actor, play, hurt, dropTable, stayDead)`: the finishing blow
  (`Enemy_StartFinishingBlow`: the flash, every actor held a few frames, its sound, as the game's enemies on every
  killing blow), a puff of smoke and the sound of it going, a drop from the game's tables (`Item_DropCollectibleRandom`,
  `sDropTable`: 0x00 to 0x100 by 0x10) bent as the game's arrows bend it (a fire arrow's 30 arrows, an ice arrow's
  heart, a light arrow's purple rupee: told by the hurt's `source`, never the damage bits, which the mod's weapons
  borrow, so the fire power's fire doesn't count as a fire arrow), its stay-dead flag set, then `Actor_Kill`: the
  last enemy of Link's room to go clears the room (`z_actor.c`'s `Actor_RemoveFromCategory`), unless its place line
  made it `MODPLACE_NOT_ENEMY`. A big one whose death is a sequence uses `ModDeath` (the boss kit's) in a cutscene of
  its own on the side gate.
- **Staying dead** is the game's rule: a room's enemies are back whenever it loads again, unless it was cleared this
  cycle (`Actor_Spawn` refuses `ACTORCAT_ENEMY` there), or unless its own flag says it's dead. That flag is in its
  params, the kit's for every enemy: `MODENEMY_PARAMS(drop, flag, how)`, its drop table (5 bits: the table's number, or
  `MODENEMY_NO_DROP`, 0x1F0, past the game's tables, which `Item_DropCollectibleRandom` drops nothing for), its flag
  (7 bits) and how (`MODENEMY_STAY_SWITCH`: the room's switch flag, kept for the cycle at 0x00-0x3F, the visit at
  0x40-0x5F, the room at 0x60-0x7F; `MODENEMY_STAY_PLACE`: a place flag, by its row's name, a `cycle` row or a `keep`
  row for ever; or neither), with two bits of the enemy's own (`MODENEMY_OWN`). `z_mod_place.c` and the rooms of the
  mod's own scenes include `mod_enemy.h`, so a place line or a room's actor can name it, as `MODSOLID_PARAMS`;
  `check_places.py` checks a line's drop, flag and names, and `mod_flags.py --check` refuses a place flag by number
  there (both as for `MOD_FLAG_SAVED`).
- **Hidden but to the Lens of Truth**: `ModEnemy_SetHidden` sets `ACTOR_FLAG_REACT_TO_LENS` (a macro), which the game
  draws only in the Lens' pass in a room of `LENS_MODE_SHOW_ACTORS` (the usual), still hurt and hurting.
- **Noticing Link**: `ModEnemy_Notices(actor, play, range, fov)`, within range, within `fov` either side of where it
  faces, nothing solid between its eyes and his body (`ModBoss_CanSeePlayer`), and not hidden from it: the Stone Mask
  (as from the game's enemies that look), sunk into a Deku flower, or diving.

**Where its code is.** Every byte of the code segment is a byte less for the actors' heap in every scene (the
overlay-kit rule: [Memory](#memory)), so `ModEnemy_Die` and `ModEnemy_Notices` are an **overlay kit**:
`src/kit/mod_enemy.inc.c`, static functions that an enemy's C file includes after
`mod_enemy.h` (`#include "kit/mod_enemy.inc.c"`), compiled into its overlay and loaded only while one of it lives. Two
overlays that include it never define one symbol (every overlay is linked into the one ELF), IDO leaves out a static
function an overlay never calls (`ModEnemy_Notices` costs an overlay 112 bytes, `ModEnemy_Die` 304), and they're
`UNUSED` so GCC doesn't warn of one. The aliases cost nothing anywhere.

**The template** (`tools/templates/enemy.c.in`, `kit.py new-actor --kind enemy`) puts them together, about 3.5 KB of
overlay: an `ACTORCAT_ENEMY` with `ACTOR_FLAG_ATTENTION_ENABLED | ACTOR_FLAG_HOSTILE` (lock-on with the red arrow, the
battle music within 500 units), waiting where it was put until it notices Link (`ModEnemy_Notices` every third frame),
then after him on `ModSteer` (its ground kept with `ModHome`; whom it goes for `ModTarget`'s: the Stone Mask hides him,
an Elegy shell nearer it draws it), its bite chosen from a `ModAttacks` table and run as a `ModMove` timeline (a
wind-up that turns after him while a `ModWarn` ring shows where it'll land, the bite, an opening where blows count
double), landing through `ModStrike` (his guard, his situation and the void known). Blows on its one cylinder are read
with `ModHurt_Read` against its own copy of the kit's damage table, into `ModStatus` (stunned, burning, frozen, lit,
the game's own effects over its body) and `ModHealth`; a blow that hurts it makes it flinch back along the blow; dead,
`ModEnemy_Die` with its params' drop and flag, which its Init asks first (killed before: it isn't there). Unseen too
long, it goes home. Its own first bit hides it but to the Lens. Everything runs from its update, so a time stop freezes
it; the gathering freezes it and a boss's `ModBoss_ClearEnemies` kills it as the game's enemies, unless a fight claims
it (`ModSpawns`).

**Played in CI.** The trial build (`kit.py trial`) makes `En_Trial_Enemy` with `new-actor --kind enemy` and puts it in
the trial dungeon's fight room beside its three Keese, `MODENEMY_PARAMS(0x90, 0x02, MODENEMY_STAY_SWITCH)` (rupees
always, dead for the cycle). The play test's trial route goes through the shutter, finds it by its actor id (read from
the trial checkout's patch, checked against IDO by check.sh), swings the sword at it while it's in front, and passes
when it flashed red (its `ModHealth` took a blow), died, its drop appeared where it fell and its switch flag is set.

## Conversations and people

*The rules for adding one (what it's built on, and what it never does) are adding-things.md, "A person"; this section is
how it works.*

A person of the mod's talks through `ModTalk` (`src/mod_talk.h`): its conversation is a table of lines in its own data
(`ModTalkLine`: what the line does, the lines it goes on to, its text, item, price, test and flag), run every frame
from its update by `ModTalk_Update`. A line says a box (SAY), asks a question with two or three answers (ASK: the next
line is the answer's), tests a `ModCond` (IF), gives an item (GIVE), asks to see one (TAKE), takes rupees (PAY), sets a
`ModFlag` (FLAG), hands the actor a step of its own (EVENT: `ModTalk_Event` says which, `ModTalk_Go` goes on), or ends
it. A person starts from `tools/kit.py new-actor --kind npc` ([adding-things.md](adding-things.md#a-person)).

Talking is the game's own, step by step as its people do it:

- **The offer.** Idle, the kit follows the table from its start past its IFs (only questions: nothing is set, paid or
  given before the talk begins) to the first box, puts its text in the actor's `textId`, and calls `Actor_OfferTalk`
  while Link is free for it (`ModLink_CanAct`: no cutscene, text box, boss fight or scene change, time moving, and on
  his feet: not on Epona or at a wheel, where the game's get-item holds him and crashes). Player takes the offer on A
  and shows that box himself (`Player_StartTalking`, `Player_SetupTalk`, after putting away what he holds), and the
  actor sees its offer taken (`Actor_TalkOfferAccepted`). A table that would start with anything but a box isn't
  offered. No offer comes in stopped time: it runs from the actor's update.
- **Each box.** `Message_GetState` says where the box is and `Message_ShouldAdvance` whether it was answered this frame:
  A, B or C-up on a plain box, as the game's own go on (`TEXT_STATE_DONE`, or `TEXT_STATE_EVENT` for a box ending in
  EVENT, which the game never closes by itself); A only on a choice box (`TEXT_STATE_CHOICE`, its answer
  `msgCtx.choiceIndex`). Actors update before `Message_Update` (`z_play.c`), so the next box goes on in the same box
  (`Message_ContinueTextbox`) before the game's own update would close a plain one, and the last is closed
  (`Message_CloseTextbox`). If its box is gone or another text has taken over (the actor frozen or killed with its box
  up, a box closed by something else), the conversation stops where it is (`MODTALK_STATE_ENDED`), nothing more run.
- **A question.** A choice box is new-text's `--choices`: the question's lines, then `TWO_CHOICE` or `THREE_CHOICE`
  on a line of its own and the choices in green, one a line, the box's last (the game draws the cursor on the box's
  last lines, `choicePosY`, `z_message_nes.c`; `tools/check_mod.py` checks every choice box for it, a question sharing
  a line with the first choice included, and new-text refuses a choice of more than one line).
- **A gift.** A game item (`GI_*`) is offered on the frame its box closes from any distance
  (`Actor_OfferGetItemFar`): Player's talk ends a frame later and goes straight on to the get-item, held up with its
  fanfare and its own text, as the game's people hand things over (`Player_Action_Talk`, `Player_ActionHandler_2`).
  Player takes only the talk's own actor's offer there, and a talk with the actor locked on begins as far off as the
  lock-on holds (`Actor_OfferTalkExchange` tests no range then: 350 to lock on, 525 before it lets go), past the
  game's people's 300, which would leave the talk ended and the gift never given. After that it's offered within 300
  (`Actor_OfferGetItem`) only while Link is free for it (`ModLink_CanAct`, as `ModReward_Offer`: Player takes an
  offer by himself, without A, once he's free and near), until he has it (`Actor_HasParent`; the parent cleared, or
  a time stop would leave the actor unfrozen); free a moment without taking it, the conversation ends there, nothing
  given (no flag set: it's offered again next time), so it's never held up later out of nowhere. A box after it takes
  the talk up again by itself: the actor offers it with `PLAYER_IA_MINUS1` (`Actor_OfferTalkExchange`), which Player
  takes up as his get-item ends, and auto-accepted (`ACTOR_FLAG_TALK_OFFER_AUTO_ACCEPTED`) when Link is already free;
  if he's walked off it's given up, before anything is offered on that frame (an offer is Player's until the end of
  his next update: A then would show a box the kit no longer runs, and a choice box nobody closes). One of the mod's items has no get-item of the game's to be held up with (no `GI_*`, no
  draw, no one-byte text: [The item registry](#the-item-registry)), so it's `ModItem_Give` at once, with the small item
  fanfare, and the box goes on: its next box says what it was. Unless the actor has the give kit (`src/mod_give.h`,
  the overlay kit `src/kit/mod_give.inc.c`, included before this one, and `ModTalk.give` set): then its box closes as
  for a game item, Link is held up with it once he's free of the talk (`ModHold`, a cutscene's kind; the item given
  as he's held, his `gPlayerAnim_link_demo_get_itemB` played on the hold's first frame, the get-item fanfare, its icon
  over his head through the registry's `ModItem_Icon`, the line's `text` its "got it" box or none), and the talk is
  taken up again as after a game item. Where he can't be held up (a cutscene, Epona, a wheel, off the ground, a boss
  fight) it's given at once, as before. The minigame kit's `MODGAME_REWARD_MOD_ITEM` does the same with `ModGame.give`.
- **An item shown.** After the TAKE line's question, the game's own item prompt, message 0xFF, as every person of the
  game's asks: `Message_OpenText` lights the C buttons for it (the HUD on `HUD_VISIBILITY_A_B_C`, so `C_BTN_ITEM` reads
  them), puts "Stop" on B and holds A and B off a moment (`unk_06`). The game's people read it with `func_80123810`,
  which hands the item to Player for him to hold out, and Player's table (`Player_ItemToItemAction`) refuses a mod
  item with the error sound. So `ModTalk_Shown` reads the press itself, as that function does but with the mod's
  items asked of the item registry first and Player never told: the item on the C button pressed, -1 for A or B (or an
  empty button, with the error sound), and the prompt let go as the game lets it go. The item a TAKE line names is
  taken if it's used up: a bottle's content (the bottle left empty on its button, `Inventory_UpdateBottleItem`), a
  trade item (the Moon's Tear to the Pendant of Memories: `Inventory_DeleteItem`); the rest is only looked at (a mask,
  the mod's own: the registry gives, it never takes back). `MODTALK_ANY` ("show me anything") only ever looks: shown
  a quest's one-off (the Room Key, a Zora Egg), a person mustn't keep it.
- **Rupees.** `Rupees_ChangeBy` only adds to the accumulator the HUD counts out, so PAY counts it with the wallet: what's
  still to be taken off all of it, what's still coming only up to the wallet's size (`Interface_Update` drops the rest
  once the wallet is full, so a big gain mustn't buy past it).
- **Tatl.** Her C-up hint on an actor Link targets is `hintId`, its message 0x1900 plus it
  (`Player_ActionHandler_Talk`); `ModTatl_SetHint` and `ModTatl_Say` are the kit's (`src/mod_boss_show.h`), a boss's
  `ModBoss_SetTatlHint` and `ModBoss_TatlCallOut` (`src/mod_boss_names.h`'s part 3: macros, no code). new-text's
  `--tatl-hint` writes a hint's message and define (the next hint id from 0x65).
- **A text the actor picks.** A SAY or ASK line whose text is `MODTALK_TEXT_PICKED` (0xFFFE, no message's id) shows
  the one the actor last gave `ModTalk_Pick` (`ModTalk.picked`): a remake's own person's line by name, chosen by the
  day, his form or his mask (`MOD_GAME_TEXT_*`: [A game person's talk](#a-game-persons-talk)). Every place the kit
  reads a line's text to open or go on with a box (`ModTalk_Next`, `_StartAt`, `_Prime`, `_Offer`, through
  `ModTalk_TextOf`) reads the picked one, so Player's own offer opens it (the actor's `textId`). The actor picks every
  frame no conversation is on, before `ModTalk_Update`, and a conversation keeps what it began with. A line picked so
  must be one box run that ends there: its header naming a next message, the game would go on to it by itself past
  where the kit reads the box, and a choice nobody answers (`tools/kit.py new-game-text` and
  `tools/check_game_text_ids.py`, with the ROM, refuse either). A GIVE's text is its "got it" box and a TAKE's its
  question, the mod's own.
- **A talk the actor begins itself.** Two ways, both from a line of its own (`ModTalk_Begin`: the FLAGs before its first
  box set at once, nothing while a talk is on). `ModTalk_StartAt` opens the box itself wherever Link is, once he's free
  of cutscenes and text, as the game's minigame hosts call out (a minigame's result): no talk of Player's.
  `ModTalk_Call` calls Link over, as the game's sword master calls him to a lesson: Player's own talk offered from
  `MODTALK_RESUME_RANGE` (400) with its first box, auto-accepted (`ACTOR_FLAG_TALK_OFFER_AUTO_ACCEPTED`,
  `PLAYER_IA_MINUS1`), so Link turns to the actor and is held in a real talk, its camera on. Player refuses it in the
  air or locked on to another actor, so it's made once Link's free and on his feet (`ModLink_CanAct`), and an offer he
  hasn't taken up in `MODTALK_RESUME_FRAMES` (30) is given up (`ModTalk_On` false again): what must be said is kept by
  the caller, its line the talk's start meanwhile (Link's A says it too), until its box is up, and called again. No
  voice takes it: an auto-accepted offer is the person's own (`ModVoice_MayTake`).

**Where its code is.** The kit is an *overlay kit* (the overlay-kit rule: [Memory](#memory)):
`src/kit/mod_talk.inc.c`, static functions each actor that talks includes once, after its own header. Its 3680 bytes
are in that actor's overlay, loaded only while it lives, and two overlays never define one symbol (every overlay is
linked into the same ELF). `tools/kit.py templates` writes a file that includes it and uses every name of
`src/mod_talk.h` once, read from the header (each type, kind, constant and macro: a macro is only compiled where it's
used), so check.sh compiles it on its own as well as in the template, and a name added to the header with it.

**The person template** (`tools/templates/npc.c.in`, `npc.h.in`): `ACTORCAT_NPC`, lock-on and friendly, on
`GAMEPLAY_KEEP`. It turns to Link when he comes near and follows him with its head (`SubS_TrackPoint`, as the game's
people), blinks (`FaceChange_UpdateBlinking`: open, half shut, shut), and talks: a greeting with three answers
("Just saying hi" ends it), a gift once a cycle (a red rupee, held up; its place flag, a `cycle` row of the save-flag
registry, set as Link has it, and an IF on it), its answer once it's given, and anything Link shows it looked at (never
taken). Its
model is a generator of its own, `tools/gen_<name>_model.py` from `tools/templates/person.py.in` (a stand-in villager
in a blue tunic on `modelkit`: its body, its head drawn turned about its neck, its hair painted into it, its eyes three
ways, each painted where the head leaves them out), 16.3 KB with the kit.
Its Destroy ends what it began (`ModTalk_End`: its own box closed, and Link's talk with it let go), so nothing is left
pointing at it after a room or scene change, and the revolver can kill it as any person (`ModNpcKills_CanKill`: its
update replaced, its talk simply stops; `MOD_ACTOR_NOT_PERSON` in its traits row for one that mustn't die). The Moon's
Joy leaves whoever Link is talking to alone, as it does the game's people.

**The trial's person.** `tools/kit.py trial` makes `En_Trial_Person` with the template as it comes and puts it in the
middle of the Trial Hall with a place line; the play test's trial route talks to it three times (a choice, the gift
and its flag, the answer once given, an item shown: [The play test](#the-play-test)).

**What it can't do.** Text built at run time (the game reads its messages from the ROM's table; numbers come only
through its fixed codes: rupees, time, points), text input, a mod item held up with the game's fanfare, Link holding
out what he shows (Player's exchange isn't used), and the mod's items taken back.

### A game person's talk

*The rules for adding one are adding-things.md, "A game person's talk" and "A game person remade"; this is how it
works.*

What the mod says for a person of the game's is never a line of the person's actor. Player's one line in its talk
handler (`Player_ActionHandler_Talk`: `Player_StartTalking(play, ModHooks_TalkStart(play, talkOfferActor))`) asks the
dispatcher's `onTalk` point whom Link talks to as he takes an offer on A. `ModVoice_MayTake` (`src/code/z_mod_voice.c`)
first lets through only Link's own A on the person's own offer: never the C-up to Tatl, Tatl's lines, a cutscene offer
(`textId` 0xFFFF), an item shown or a talk after one, a person calling out (its auto-accepted offer, a hand-back), and
only while Link is free (`MODVOICE_LINK_NEEDS`: no cutscene, text, fight, a time stop, scene change, Epona or wheel).
Then the rows are asked in order, each given the person and an empty `ModSay`: the squash's (a squashed person's
filler), the item registry's (`ModItem_OnTalk`: the reactions of `src/mod_reactions.def`), the voice module's
(`ModVoice_OnTalk`: the voices of `src/mod_voices.def`, the first whose person it is and whose `when` holds). The first
claim wins: `ModVoice_Speak` spawns a voice (`ovl_En_Voice`, `ModActor_Spawn` at the person's focus, `MOD_SPAWN_NO_CULL`)
and Player talks to it instead. With no claim, no room in the heap, or a table with nothing to say (its IFs found no
box: `ModTalk_Prime`), Player talks to the person as ever.

The voice is an invisible person of the mod's on the conversation kit: it copies the person's focus, cylinder,
distances and attention so Player's talk with it looks like the person's, takes what it was spawned for from the
pending slot (`ModVoice_Take`, emptied whatever the spawn gave), and builds its table: a reaction's box (SAY), its
"said" flag (FLAG: a place flag, a week event row, or a module's RAM bit, `MOD_FLAG_RAM`), then the end or, for
`MODSAY_THEN_THEIRS`, the hand-back; or a voice's table from `voices.inc.c`. While it speaks, the person is held
still (`ModActor_Freeze`, topped up each frame, let go as the voice goes). Its talk over, it waits for Player to be
done with it, then hands Link back (`ModVoice_HandBack`: the person's `ACTOR_FLAG_TALK_OFFER_AUTO_ACCEPTED`, set only
when it's clear and let go by the voice row's `post` once Player takes the talk, after 30 frames or with the person
gone), and the person's own talk begins as when it calls out to Link. Link's lock-on passes back to the person
(`ModLink_PassFocus`).

A person that can't offer itself (frozen, held, squashed) is talked to through `ModVoice_Stand`, asked every frame by
whoever keeps it so: one voice stands at the nearest such person to Link, takes its attention (the person's
`ACTOR_FLAG_ATTENTION_ENABLED` cleared while it stands, put back as it goes, so Z locks onto the voice), offers with
the kit's own offer (the person's cylinder plus 40), and lapses two frames after the last ask, never mid-talk (a spawn
that fails is tried again after 20 frames).

Whom Link talks to, for what notes or leaves alone a person, is `ModVoice_Person(player->talkActor)`: the voice's
person while it speaks (the boss kit's talk note, `MOD_TRIGGER_TALKED` and `ModNote_Talk`, kept through a pending
hand-back by `ModVoice_HandingBack`; telekinesis and the gathering leaving him alone).

A person of the game's remade (`new-actor --kind npc --remake ACTOR_X`) is an actor of the mod's with the vanilla
actor's body, category, flags, cylinder, scale, focus (an `Actor_SetFocus`, or a `focus.pos.y` raised by hand) and
mass (its `CollisionCheckInfoInit`'s: the sword master stays `MASS_IMMOVABLE`, so Link can't shove him), standing in
its place by a REPLACE line of the scene additions table: `ModPlace_Is(actor, ACTOR_X)` holds for it there, so a
reaction or a voice for the person is said to it too.

What the person says in the game, the remake says by name, never by number and never with the words in the repo: the
game's lines registry, `src/mod_game_texts.def` (`MOD_GAME_TEXT(NAME, ACTOR_X, firstId, count)`, its comment saying
what picks one; `src/mod_game_text.h` turns it into `MOD_GAME_TEXT_<NAME>`, the first id: defines, no bytes), read by
the conversation kit's `MODTALK_TEXT_PICKED` after the remake's `ModTalk_Pick` (`MOD_GAME_TEXT_KENDO_FORM + 3 x form +
day`, say). Its words stay the player's ROM's: the game shows its own message. `tools/kit.py new-game-text` adds a line
only for an actor of the game's whose own source names the first id (that proves it's his line), and with the ROM
extracted prints each message's shape (`kit.py game-text`: boxes and how it ends, numbers only) and refuses one that
goes on to a next message or ends in a choice; `tools/check_game_text_ids.py` checks the same of every line, and that
no C file of the mod's names a game message by number (`Message_StartTextbox`, `_ContinueTextbox`, a `textId` set to a
number outside the mod's ranges).

**The sword master** (`ovl_En_Swordmaster`, the game's `ACTOR_EN_KENDO_JS` remade, in his place in the school's front
room every half-day; the back room's master on the last night stays the game's). His talk is a table of the kit's: to
Deku, Goron and Zora Link and under a mask of the game's, only the game's own line by name (`TALK_GREET_ONLY`, a PICKED
SAY); to Link as himself, his own greeting by the day and a menu, the charm's tale and his offer (Yes: Tatl's
line on the bird straight after, the journal given if Link hasn't it, the quest begun with a FLAG of kind
`MOD_FLAG_QUEST`), then a reminder, the item prompt for the relic, and his line once he's seen it (the quest's step 3).
Wearing the charm, a line of its own. By day a collision-only screen (`MOD_SOLID_SCHOOL_SCREEN`, spawned from his
update in front of the training floor) keeps Link before him; on the last night from 23:00 he gives the game's entry
back (`ModPlace_GiveBack`), whose own Init leaves the sign.

Once he's asked to see a blade stomped flat (his quest's step 3) the school's blade rest wakes ([The blade registry, and
the blade slot](#the-blade-registry-and-the-blade-slot)), and he's the blade note's one taker: each update he takes it
(`ModBlade_TakeStomped`; a scene's start forgets it, so only a stomp in his school reaches him), gives his verdict
(`EnSwordmaster_Reaction`) and records what he saw at once, so a call never heard or a scene change loses only his
words. The first blade he sees flattened does the charm's quest (`MODQUEST_DONE`, the charm's lesson) and begins the
great blades' (`MOD_QUEST_GREAT_BLADES`, kept); each of the Gilded, the Great Fairy's and the Fierce Deity's swords seen
flat is a kept place flag (`MOD_PLACE_FLAG_SWORDMASTER_FLAT_*`, in any order), and with all three seen the great blades'
quest is done. His verdict waits (`react`, his talk's start meanwhile) until its box is up: he calls Link over
(`ModTalk_Call`) once Link's been free, on his feet and within reach, and the master himself unsquashed, for
`EN_SWORDMASTER_REACT_SETTLE` frames in a row. What he says: a great blade new to him, its flat look by name (a gold
leaf, a bubble wand, a paddle), then how a flat blade is mended the first time (`MOD_PLACE_FLAG_SWORDMASTER_MEND_TOLD`)
and Tatl on the next great blade he hasn't seen; one he's seen before, again; a blade flat already, and how it's mended;
but a great blade flat already that he never saw flattened (stomped flat on his last night from 23:00, when his place is
the game's, or after the revolver, with no update of his to take the note) counts the first time he sees it stomped: his
record and his verdict on it, as if it had been beaten flat before him; the katana's refusal; once all three are seen,
enough; another line flattened or one unharmed, how the great blades stand; the awakened sword stomped again, nothing
(an awakening is his bow, below). Talked to, his menu's first answer is the great blades' once he's seen one flattened:
under way, how a flat blade is mended while one of Link's is (`MODCOND_BLADE_FLAT` with `MODCOND_BLADE_ANY`) and Tatl on
the next; all three seen, his question (does Link remember a great blade from his past?
`MOD_PLACE_FLAG_SWORDMASTER_PAST_ASKED`, kept: phase 5 begins its quest from it), and asked again after. The mend is
said at most once in a talk. Tatl's C-up hint on him (`ModTatl_SetHint`, each update) is the great blades' while they
wait (his quest at step 3 or on, the great blades not done), else who he is; his lock-on is the game's master's, never
refused (a remake that sets a hint keeps it: `tools/check_places.py`).

**The awakening, and the bow** (phase 7). Once the blade from Link's past is his (phase 6's pull), his wonder at it
goes on to a nudge while it still sleeps (`TALK_IF_ASLEEP`: the Master Sword his by its bit, `MODCOND_BLADE_OWNED`,
`ModBlade_OwnedSaved`): try it on his mat. Stomped awake there, the note's `AWAKENED` is his too, but the bow is keyed
on the awakened line his by its bit with the mystery block's quest (`MOD_QUEST_MYSTERY_BLOCK`) not begun and Link
human (`EnSwordmaster_AwePending`), so an awakening he never saw (his last night, the revolver, a scene left first)
counts the first time Link is within `EN_SWORDMASTER_AWE_SIGHT` of him, and a note with the line not his says nothing.
His awe (`EnSwordmaster_Awe`, `awe` and `aweTimer`, a step a frame from his update so a time stop freezes it): a double
take (a hop, his own flailing, `NA_SE_MOD_DOUBLE_TAKE`; his stunned line made his talk's first, so Link's A hears it at
once while his call waits for the flailing to end), trembling while his call comes, and at his talk's `EVENT` (the
stunned box an `--event` box, kept up) a bow eased in, the talk going on once he's bowed (or after
`EN_SWORDMASTER_BOW_FRAMES`) and up again once it's over. Nothing of the game's skeleton bends him: the bow is a turn
layer on his own animation (`ModSkel_Turns`, `MODSKEL_TURNS`: his torso's and head's `rot.x`, bent down).
Bowed, he confesses (the mask he took from a weird angry fella, hidden in a mystery block in the Laundry Pool), the
quest's first step (`MOD_QUEST_MYSTERY_BLOCK_STEP_HIDDEN`) is set by a `FLAG` line, and Tatl has her say. After it his
wonder goes on to the block's reminder (`TALK_PAST_DONE_NEXT`, `COND_BLOCK_BEGUN`), and once the quest is done (phase 8:
the mask found) to his later line; Tatl's hint on him is the block's while it waits. The quest and the awakened sword
carry through the Song of Time (a kept quest, a blade bit).

**The trial's bean seller.** `tools/kit.py trial` puts the game's bean seller (`ACTOR_EN_MS`) in the Trial Hall's own
list, a voice for him (`new-voice TRIAL_MS --then-theirs`) and his remake (`En_Trial_Remake`, in his place while the
hall's switch flag 0x22 is set); the trial route talks to the voice, his own talk after it, the remake, and plays the
Song of Time where the trial's game-song lines take it ([The play test](#the-play-test)).

Code: `ModHooks_TalkStart` and the voice module (`MayTake`, `Speak`, `Take`, `HandBack`, `Stand`, `Person`, its rows)
are in the code segment, Player's overlay only its one call; the voice and its tables are an overlay, loaded only while
a voice speaks or stands (one at a time).

## People's hours, paths and shops

*The rules for adding one (what it's built on, and what it never does) are adding-things.md, "A person with hours" and
"A shopkeeper"; this section is how it works.*

Two more overlay kits for people (6.4), beside the conversation kit and on it: where a person is at each hour of the
three days, and a counter shop. A person starts from `tools/kit.py new-actor --kind npc` with `--schedule`, `--shop` or
both ([adding-things.md](adding-things.md#a-person-with-hours)).

**Hours** (`src/mod_schedule.h`, `src/kit/mod_schedule.inc.c`). The game's own people decide where to be with schedule
scripts (`Schedule_RunScript`, `z_schedule.c`), which only answer "which line now": walking, hiding and talking are each
person's own code. The mod's are a table in the person's own data, `ModScheduleLine`: the days (the game's day turns at
6:00, so the night after a day is that day's), the hours from and to (as a `ModCond`'s: across midnight when `to` is the
smaller), the scene and room (an instance in that room: a person in two scenes or rooms is an actor placed in each,
reading the same table), what it's doing (a state number of the actor's own), its path or spot, and a test (a
`ModCond`). `ModSchedule_Place`, every frame from the actor's update, takes the first line that holds:

- **a path** of two or more points is walked from its start at the line's `from` to its end at its `to`, straight from
  point to point at an even pace over the ground, the share of the line's hours gone by (the game's time pathing,
  `SubS_TimePathing_*`, curves round its points instead, which on a path written by hand would cut a corner through a
  wall); its x and z set from the clock, its height its gravity's and the floor's, facing the way it goes;
- **a path of one point** is a spot it stands at; **no path** (`MODSCHEDULE_HOME`), its home, where its place line put
  it;
- **no line** holds: it's **away**. Its draw is taken off (every feature of the mod's that aims at people, the revolver,
  the gathering, telekinesis, the hookshot, passes over an actor with no draw, and the game draws neither it nor its
  shadow), its lock-on too, and the template does nothing else (no talk, a talk that was on ended, no collision). Both
  are given back as a line holds again, and it's put there at once (a move of more than 50 units in a frame is a jump:
  its height set too, and where it was, or its wall check would sweep it back).

Nothing is saved and nothing is kept between frames but where it's drawn: the clock says where it is, so after the Song
of Time, a reload, the Song of Double Time or a scene change it's simply there. The clock stops in a time stop, in a
boss fight (`MODBOSSFIGHT_HOLD_CLOCK`), while a text box is up (`Environment_UpdateTime`) and in a cutscene, and the
person stands still with it; the Inverted Song of Time slows its walk. `ModSchedule_Init` places it in Init, so it's
never drawn a frame where it shouldn't be, and keeps the draw and lock-on it was set up with. `ModSchedule_Now` is a
pure query any actor can ask (is she at the laundry now?).

**Paths.** A `ModPath` is the game's `Path` (a count and its points, read through `Lib_SegmentedToVirtual`, which leaves
an address in RAM as it is), so three kinds are one: the actor's own points in the world (`MODPATH(points)`), its own
points from its home and turned with it (`MODPATH_FROM_HOME`: x to its left, z ahead; the template's, so it walks the
same wherever it's placed), and the scene's own path n (`MODPATH_SCENE(n)`: `play->setupPathList`, as the game's people
read theirs; NULL in a scene with no list, and the person stays home). `tools/kit.py room SCENE_X` prints a scene's
paths from your ROM (numbers only; the list has no length, so it's read as far as the file shows: `scenekit.path_list`),
and a scene of the mod's own has its description's (`scenekit.ScenePath`, in order: its `SCENE_CMD_PATH_LIST`, each
point checked over a floor; the scene template has a stand-in walk). `tools/check_scenes.py` reads every linked scene's
list the way `room` does and wants every path it was written with, each as long as its points, and a scene with paths
to have the list in its header.

**Shops** (`src/mod_shop.h`, `src/kit/mod_shop.inc.c`). The game's shops are each their shopkeeper's code, with a shelf,
a cursor and a camera of their own, over a table of the game's (`EnGirlA`'s `sShopItemEntries`) that has no line for
anything of the mod's: none is reused. A shop of the mod's is a conversation (`ModTalk`): its stock a table of
`ModShopItem` (the item, a `GI_*` or one of the mod's; its price; its box, what it is and its price and three choices,
"I'll buy it", "Something else", "No thanks"; a place flag if it's sold once, ever or a cycle; a `ModCond` for when it's
on offer; its get-item model's object and draw id), and `ModShop_Init` fills the person's conversation table with its
lines: its welcome, then each item's box, `PAY` its price (the accumulator counted with the wallet), `GIVE` it (a game
item held up with its fanfare and its own text, the talk taken up again for the thanks; one of the mod's held up by the
give kit the same way, `src/mod_give.h`, whose `ModGive_DrawIcon` also draws the counter's icons), `FLAG` it sold, and its own boxes for "you can't carry it", "not enough", thanks and "sold out". The
game's text can't be built at run time, so each item has a box of its own and the shopkeeper offers them one at a time,
as the game's shelves show one at a time: a menu of them all would be a message to keep in step with the stock by hand,
and couldn't leave out what's sold. `ModShop_Update`, every frame before the conversation runs (the kit reads its table
every frame), says where each answer goes: what's on offer (its test holds, its flag isn't set: none, "sold out"),
"Something else" to the next on offer, round again, and "I'll buy it" to "you can't carry it" when Link has no room for
it, as the game's shops ask before a sale (`EnGirlA`'s tests): a quiver, bomb bag, nut or stick bag that's full or
missing, no empty bottle for what goes in one, a full wallet for rupees, one of the mod's items he has (the registry
gives one of each). `ModShop_Draw` stands what's on offer in a row on its counter, turning (the one it's offering three
times as fast): a game item's get-item model (`GetItem_Draw` from its object at segment 6, as `EnGirlA` draws them, the
object asked for at the end of the scene's list with `ModObject_Request`, and asked for again after a room's change
takes it), one of the mod's its icon (`ModItem_Icon`, turned to the camera: the registry's icons are shared by every
caller, up to `MOD_ITEM_ICONS` of the mod's items a frame in all, a block of the actors' heap each while it's drawn, so
one past them in view, or one the heap has no room for beside its margin, is left off, as is one just put on it for the
frame or two until a block is free).

**The templates.** `--schedule`: the person's table is the morning at home (6:00 to 12:00), the afternoon walking its
path (200 to its left, then 330 ahead, from 12:00 to 18:00), the evening at the walk's end, and after midnight away;
walking it faces its way (its head still follows Link), standing it turns to him. `--shop`: its conversation is the
shop's (a red potion, ten arrows, a piece of heart sold once ever on a keep place flag, `MOD_PLACE_FLAG_<NAME>_SOLD`),
offered from 150 across its counter, its items drawn 70 in front of it and 40 up (where a counter goes: a solid piece of
the kit's, two `MOD_SOLID_BLOCK`s sunk 20 into the floor), and a shopkeeper's texts instead of a person's. Both: it
sells only in its morning (its line's `doing` is its "selling"), and elsewhere says it's closed. A person's overlay is
about 17 KB with hours, 18 KB with a shop and 21 KB with both (the schedule kit 2.5 KB, the shop kit 4 KB, each only in
the overlays that include them; the code segment has none of it).

**The trial's shopkeeper.** `tools/kit.py trial` makes `En_Trial_Shop` with `--schedule --shop` as it comes, adds the
mod's flyer keys to its stock as [adding-things.md](adding-things.md#a-shopkeeper) adds an item, and places it in
the Trial Hall's west half behind a counter of two stone blocks; the play test buys from it and moves the clock through
its hours ([The play test](#the-play-test)).

**What it can't do.** The game's own shelf shops and shopkeepers for the mod's items (their code and `EnGirlA`'s table
are the game's), a menu listing a stock (text isn't built at run time), and the Bombers' Notebook's entries for the
mod's people (its 20 people and their photos are a fixed table of the game's: 6.10's quest log is the mod's own).

## Solid pieces

*The rules for adding one (what it's built on, and what it never does) are adding-things.md, "A solid piece"; this
section is how it works.*

Things Link stands on or walks into, with collision of their own: platforms that stay, move, turn or drop away under
him, gates that rise on a flag, walls, bridge planks, blocks, floor switches and crystal switches that set one, a small
chamber set into an existing area. A vanilla room's own geometry can't be changed (it's the ROM's), so these are
actors, put into a room by an ADD line of [the scene additions table](#places-the-scene-additions-table), and what no
line places is never spawned.

- **The pieces are lines.** `src/mod_solids.def` (`src/mod_solid.h`) is one line per piece: its shape, what it does
  (`MODSOLID_STILL`, `_MOVE` to its far end and back resting at each, `_TURN` on the spot, `_RISE` to its far end
  while its flag is set, `_FLOOR_SWITCH`, `_HEAVY_SWITCH`, `_CRYSTAL`, `_FALL` a moment after Link steps on it), its
  speed and its far end (in its own frame, turned by its yaw). The kit's one overlay, `ovl_Obj_Mod_Solid`
  (`ACTOR_OBJ_MOD_SOLID`, `ACTORCAT_BG`, its object `GAMEPLAY_KEEP`), runs them all: its params are
  `MODSOLID_PARAMS(piece, flag, variant)`, a line's place (6 bits), a flag (7 bits: the room's switch flag, or with
  `MODSOLID_PLACE_FLAG` a place flag) and a variant (`MODSOLID_HOLD`: a floor switch held only while pressed, a
  crystal that toggles; `MODSOLID_INVERT`: a RISE piece risen until its flag is set; `MODSOLID_ON_FLAG`: a MOVE, TURN
  or FALL that waits for its flag). A gate and the switch that opens it are two lines with one flag. A piece with a
  behaviour of its own is its own actor (`tools/kit.py new-actor --kind solid`, `tools/templates/solid.c.in`), on the
  same helpers: the sword master's blade rest is one (`ovl_Obj_Blade_Rest`, its mat a shape of its own, asleep and
  unattached until the quest's step it reads: [The blade registry, and the blade
  slot](#the-blade-registry-and-the-blade-slot)).
- **Shapes from the model generator.** `tools/gen_solid_pieces.py` writes every shape a line names into the overlay's
  `solid_pieces.inc.c` (or one shape for an actor of its own, `--shape`): its model (lit, flat-shaded parts in
  colours: a part with no colour is drawn in the piece's own, a crystal's lit when its flag is set) and its collision,
  built by `modelkit.collision()` from the same faces (or a simpler hull), each part with a surface preset
  (`modelkit.SURFACES`: `stone`, `wood`, `plank`, `grass`, `dirt`, `ice`, `hookable`, `climbable`, `void`, `hot`,
  `snow`, `sand`, `no_horse`, or two joined, `stone+hookable`; each the SurfaceType fields the game's own code reads:
  the material for footsteps, floor type 5 for ice, wall type 4 for a climbable face, floor property 12 for a void,
  the game's lava's floor type 3 for a burning floor, deep snow's floor type 14, the hookshot and horse bits; with the
  user's ROM extracted, `tools/test_models.py` checks that each preset's fields are on some polygon of the game's, and
  `tools/kit.py room SCENE_X --surfaces` names the preset of each of a scene's surfaces). The `screen` preset is
  an invisible wall's: stone underfoot, its polygons' exclusion flags (`COLPOLY_IGNORE_CAMERA |
  COLPOLY_IGNORE_PROJECTILES`, in each polygon's first vertex index as `COLPOLY_VTX`, which the game keeps for a solid
  actor's) letting the camera and projectiles through while Link and the actors stop at it; the `Screen` shape is a
  box of it with nothing drawn (an empty display list), 400 wide, 190 tall and 2 thick, its bottom's middle at the
  piece's place (the sword master's school's screen, `MOD_SOLID_SCHOOL_SCREEN`, spawned by him in front of his
  training floor by day). The collision is the game's `CollisionHeader`: rounded, welded
  vertices; each face split into triangles from its first point, with the normal and distance the game works out for a
  solid actor's polygons (`DynaPoly_AddBgActorToLookup`: the unit normal of (B - A) x (C - A) in s16, and
  nearbyint(-n . A)); a floor is a normal up past 0.5, a ceiling one down past 0.8, the rest walls. The generator
  refuses a shape past 64 polygons, a vertex past 13 bits, a point past s16 and a triangle with no area, and a line
  naming a shape it hasn't got (as the overlay's compile would: `sSolid<Shape>Col`). Its camera list is one entry, no
  camera of its own (`CAM_SET_NONE`): not NULL, since the camera reads the list of whatever Link stands on by the
  floor's index (`Camera_GetBgCamIndex` -> `BgCheck_GetBgCamSettingImpl`, which doesn't check). Model and collision
  are in model units (world units x 10) and the actor's scale is `MODSOLID_SCALE` (0.1): the game scales a solid
  actor's collision as its model is drawn. The pointers in an overlay are already RAM addresses (segment 0, which is 0),
  so `CollisionHeader_GetVirtual` leaves them as they are.
- **The scene's solid budget.** The game's solid actors share 50 slots (`BG_ACTOR_MAX`) and, laid one after another
  each frame, 544 polygons and 512 vertices (512 and 512 in Romani Ranch, 600 polygons in Woodfall:
  `BgCheck_Allocate`) and 30 water boxes; past those `DynaPoly_AddBgActorToLookup` stops the game ("MoveBG OSUGI"). So
  a piece's collision goes on only through `ModSolid_Attach` (`src/code/z_mod_solid.c`, a module with an empty
  dispatcher row: nothing runs outside the pieces), which asks `ModSolid_Fits`: a free slot, and its polygons,
  vertices and water boxes with every other solid actor's (counted as the game counts them, a slot taken until the
  frame after its actor lets it go, one whose collision is off for now counted too), leaving `MODSOLID_MARGIN_*` (4
  slots, 64 polygons, 64 vertices) for the game's own that come later (a door, a pushed block, an actor whose object
  was still loading). It's asked from the piece's update, not its Init: a place line's piece is spawned before the
  room's own actors (the dispatcher's `onRoomActors` comes before the game's loop), and its first update comes after
  they're all in. While two rooms are up (Link in a doorway) both rooms' are counted, so a piece that doesn't fit then
  asks again each frame until they're settled (`ModRoom_Settled`); after that, it doesn't fit and kills itself.
  A piece isn't drawn until it's solid. A shape is at most 64 polygons, so a few pieces take little of a room's budget;
  a crowded dungeon room may still refuse one: `tools/kit.py room SCENE_X` prints an estimate per room (its list's
  solid actors on their fullest half-day, each from its smallest to its largest header, against the scene's budget),
  but play-test each line. **Measured**: the play test reads the budget as `ModSolid_Fits` counts it
  (`mm.Game.dyna`) at every look at the heaps, a step's arrival fails as `place` when a piece there is left with no
  slot once the scene's settled (`Runner.pieces_attached`: `DynaPolyActor.bgId` -1), and the trial build's own step
  (only through `scripts/trial.sh`: `tools/kit.py trial` places nine pieces of 64 polygons in the Trial Field in the
  final hours) runs the refusal path: the pieces that fit attach, the rest are refused and gone, the field and Link as
  before. The sweep over every scene of the game's reads the lists' ends and how much fuller the budget gets after Link
  arrives, which is what the margins are set from; a few scenes (Stone Tower's outside, the Moon's Goron trial) have
  under one piece's worth left on their fullest half-day, where a piece of the most polygons is refused.
- **Carrying and switches are the game's.** A piece is a `DynaPolyActor` (`DYNA_TRANSFORM_POS | DYNA_TRANSFORM_ROT_Y`):
  in `ACTORCAT_BG` it updates before Player, the game moves its polygons once every solid actor has
  (`DynaPoly_UpdateContext`), and carries what stands on it by what it moved since the frame before
  (`DynaPolyActor_TransformCarriedActor`). A falling piece stops carrying as it drops, so Link falls; it comes back
  after a while once he isn't where it goes. A switch reads who's on it from the game (`interactFlags`: Link not as
  Deku, or any actor that presses switches, `DynaPolyActor_IsSwitchPressed`; Goron Link and the heavy ones,
  `_IsHeavySwitchPressed`), set by the game during their updates and cleared after the piece's own; its flag is set
  once it's all the way down. A crystal takes a hit on a cylinder round the whole piece (Link's sword, arrows, the
  hookshot, bombs), one every 20 frames.
- **A time stop wins.** Every piece moves and reads its press from its own update, which a time stop stops. A
  platform stops where it is with Link on it: the game carries him by what it moved since the frame before, which is
  nothing, so he stands on it, walks on and off it and jumps from it as from the ground, and when time moves it goes on
  from where it stopped, carrying him again. A switch stepped on in stopped time counts once time moves (the game keeps
  who stood on it until the piece's next update: the game's own switches do the same); a crystal can't be hit then (its
  collider is set from its update, as every frozen actor's).
- **What no line places changes nothing.** The table ships with no line placing a piece, so the overlay is in the ROM
  and never loaded; the code segment's part (`ModSolid_Fits`, `_Attach`, 432 bytes, and the module's row) runs only
  when a piece asks.

What it can't do: a hole in a vanilla wall (the wall is the ROM's), a floor that's a loading zone out of a vanilla scene
(a floor names an exit in 5 bits, which can't reach a place line's mod exits from 0x40: a trigger does that), and a
piece bigger than 64 polygons (a 5.4 scene). A piece moving Link into a wall is the game's to sort out, as with its own
platforms.

### A seal seen through: the Temple's barrier and its way out

`Obj_Tot_Barrier` (`src/overlays/actors/ovl_Obj_Tot_Barrier/`) is the kit's example of a wall that only one thing
opens. Its params pick one of two: the Door of Time's barrier (`OBJ_TOT_BARRIER_DOOR`) and the Temple's way out
(`OBJ_TOT_BARRIER_EXIT`), both lines of the Temple's description.

- **It stands on a screen.** Its collision is the collision-only `Screen` shape (`gen_solid_pieces.py`'s
  `ObjTotBarrier`, a little wider and taller than the opening, its edges in the stone round it), put on with
  `ModSolid_Attach` from its update and asked again every frame until it holds: refused or waiting, it stays and keeps
  asking, never failing open. The screen stops Link and his walk (he stops a wall's radius off it, which for every form
  keeps him past the Door of Time's loading plane: the Temple's En_Holl wakes at 200), but the camera and projectiles
  pass through it, so it's the actor's own colliders that meet blows.
- **Every blow turned away but one.** Two AC quads span the opening (`ObjTotBarrier.front` on the hall's side, `.back`
  deep in the doorway, so an arrow loosed point-blank, already past the front one as it's nocked, is still caught; the
  game leaves an arrow it turns away where its last move took it, up to a frame's flight past the collider, slowed to a
  crawl), read with `ModHurt_Read` against a damage table of its own: everything `MOD_DMG_IMMUNE` with
  `MOD_DMGEFF_CLANG` (a clang and a shimmer, counted in `.clangs`), and only the light arrow (`MOD_SRC_LIGHT_ARROW`)
  through. That sets its keep place flag (`MOD_PLACE_FLAG_OBJ_TOT_BARRIER_DONE`, kept through the Song of Time) at once,
  then it brightens, shatters (`ModFx_BurstSheet`'s sparkles across its sheet, the screen taken off), fades and goes
  once Tatl has said her line; flagged, its Init kills it as the room loads. The way out takes no blow at all and never
  gives way.
- **Its lines and the quest.** Each one's first-sight box brings Tatl's line once a room load (`ModTatl_Say`, asked from
  its update until she speaks); the door's also has her C-up hint. It carries `ACTOR_FLAG_FREEZE_EXCEPTION`: the game
  freezes a `ACTORCAT_BG` actor while Link talks, so it would never see the line it asked for come up, and would ask
  again once she'd done, for ever; a time stop still freezes it (its freeze timer). The door moves
  `MOD_QUEST_PAST_BLADE` on, only once begun and only forward: to its TEMPLE step at first sight, its DOOR step at the
  break.
- **Not in a flashback.** In the sword master's flashback of the Temple (`ModScene_InFlashback()`) neither spawns: the
  flashback's own director draws the door closed. `Obj_Master_Sword`, the sword in its pedestal, is drawn there as
  always but silent (no hint, no line).
- **The pull** (phase 6). With the barrier broken (the quest at its DOOR step) the sword is READY, its hint the second
  one. On the platform before it (the Temple's `PEDESTAL_TOP` landmark, `OBJ_MASTER_SWORD_GRIP_*`), facing it and free
  to act (`ModLink_CanAct`, not giant, a cutscene allowed), A is its claim's ("Grab", `MODINPUT_OWNER_MASTER_SWORD`):
  a form or a disguise is refused by Tatl's line, and a ROM without the sword's or the adult's pieces
  (`ModForeign_Has`, `ModBody_Can`) by her line and the kit's notice, nothing set. A human press begins its cutscene
  (the boss kit's director, `ModBossCs_Begin`: Link held, the hold its own; his pull `ModBoss_PlayerAct`): the sword
  rises into his hands (the stone's drawn lifted, then `MOD_WEAR_MASTER_SWORD_HELD` asked from its Draw from
  `OBJ_MASTER_SWORD_PULL_RISEN`), the light gathers and the white covers all (`ModBossFlash_Cover`). Under it, once
  (COVERED): the pedestal's flag (`MOD_PLACE_FLAG_OBJ_MASTER_SWORD_DRAWN`, a keep row), the blade given and chosen
  (`ModBlade_Give`, `_Choose`), adult Link's body (`ModBody_Become`) and `MOD_CARRY_TIME_TRAVEL` carried; then
  `ModScene_Go` to the Temple's own `TIME_TRAVEL` spawn, under white, asked each frame until it's taken. There the sword
  begins ARRIVE only on the carried bit (`ModScene_Arrived`), from its update: under the white until a cutscene can
  begin and the adult's look is in (`MODBODY_LOOK_WAIT` at most), then the white fades, he raises it (the give kit's
  hold-up with `ITEM_NONE` and `MODGIVE_OWN_LOOK`, its tall title card, the sword drawn at his hands), Tatl's line, and
  the quest goes DONE; the bit is taken (`ModScene_Done`) at its end or in its Destroy, so a game over after wakes him
  adult at that spawn with no second reveal. Drawn, it's EMPTY: nothing drawn or targeted, no A, and Tatl's line once a
  visit to the child. In a flashback it's always STILL and silent, whatever's been drawn since.
- **Its objects in both rooms.** The hall's barrier, seal and pots outlive the chamber's load only because the
  chamber's object list starts with the hall's, in its order: the game keeps a loaded object only while the new room's
  list matches the slots in order (`Scene_CommandObjectList`), dropping the rest and killing their actors. A room of a
  scene of the mod's own that's loaded beside another lists the other's objects first.
- **Its look is the mod's own.** `object_mod_tot_barrier` (`tools/gen_tot_barrier_model.py`) is one panel, a lattice of
  diamonds whose lines are its own vertices' colours (no texture, no second layer over it), drawn translucent with the
  actor's alpha.

## Scenes of the mod's own

*The rules for adding one (what it's built on, and what it never does) are adding-things.md, "A new room"; this section
is how it works.*

A scene the mod makes wholly: its geometry, collision, rooms, actors, exits, camera and light, written by a generator,
in the game's own format, listed in the game's scene and entrance tables after the game's own lines, and reached
through a door a place line puts in a room of the game's. Nothing of the ROM's is in one (only the patch is
published), and what no line lists isn't in the ROM (5.4a: a room, in and out; 5.4b: several rooms, the ways between
them, a camera a room, water, a dungeon's rooms; 5.4c: the world map's region, outdoors under the game's sky with its
light through the day, animated materials). The normal build's one scene is the Temple of Time (phase 5), a scene of
another game's pieces (below).

- **The list.** `src/mod_scenes.def` has a line per scene, `DEFINE_MOD_SCENE(mod_x, SCENE_MOD_X, title, draw config,
  restrictions, cycle flags)`, the game's `DEFINE_SCENE` fields; `tools/kit.py new-scene` writes one and `kit.py list
  scenes` shows them. A line's place is its ids: its scene id from 0x71 (the game's end at 0x70), for which the save
  keeps the game's switch, chest, clear and collectible flags as for any scene (`permanentSceneFlags` and
  `cycleSceneFlags` have 120, so seven scenes at most), and its entrance scene, named after it (`ENTR_SCENE_MOD_X`),
  from 0x6E (an entrance has 7 bits of scene). The save keeps flags by the one, and the respawn data names the other,
  so the list is append only, as the pouch's items are.
- **Five include lines.** The patch's only part in it is five `#include`s of the mod's files, so a new scene never
  changes the patch: `src/mod_scene_table.h` at the end of `include/tables/scene_table.h` (so the `SceneId` enum,
  `gSceneTable` with the segment names it declares, the restrictions in `z_parameter.c` and the cycle flags kept in
  `z_sram_NES.c` take the list's lines after the game's), the same file before `ENTR_SCENE_MAX` in the
  `EntranceSceneId` enum (`include/z64scene.h`) and at the end of `sSceneEntranceTable` (`src/code/z_scene_table.c`),
  `src/code/mod_scene_entrances.inc.c` just above that table (each scene's spawns, an entrance each), and
  `spec/mod_scenes.inc` at the end of `spec/spec`. `mod_scene_table.h` has no include guard and is told where it is by
  what's defined there: `DEFINE_SCENE` (a scene table: the line goes to the game's own macro as written, since a
  macro passing it on would expand the cycle flags' braces first and split them at their commas), `SCENE_ENTRANCE`
  (the entrance table: the row naming `<name>EntranceTable`), or neither (the enum: `ENTR_` and the scene's id). The
  enum and the table are in the list's order, so each scene's entrance scene is the row naming its spawns. The game's
  `SCENE_MAX` moves with the list; only `gSceneTable` and the two sram files' cycle flags use it, and the entrance file
  holds the list to 120 scene ids and an entrance's 7 bits, and each scene to its ids, at compile time. (5.4c adds
  the world map's region rows, below: one more include and a macro at the end of each row, none of which changes with
  a new scene either.)
- **The generator.** `tools/gen_scenes.py` writes a scene's files from its description, `tools/scenes/<name>.py` (from
  `tools/templates/scene.py.in`), a `Scene` of `tools/scenekit.py`'s: its rooms (`Room`: a model, faces in colours,
  drawn unlit with the light baked into its vertices' colours, `modelkit`'s `SHADED_OPA`; a collision, faces with
  surface presets, a floor that's a way out with `{"exit": n}`; its actors, `Place`, and objects; its kind, echo and how
  fast time goes), Link's spawns (`Spawn`: where, facing which way, and how he comes in, the start mode: E walks him 120
  units in), its exits (`WAY_BACK`, 0xFFFF, or `entrance(SCENE, spawn)`), its light (`Light`, one setting all day,
  `LIGHT_MODE_SETTINGS`, as indoors), its music and ambience, its rooms' camera (a `CAM_SET_*`, a room's own if it names
  one), its sub-keep, the ways between its rooms (`Door`) and its water (`Water`). The scene file
  (`src/scenes/<name>/<name>.c`, segment 2) is its header and what it names: the spawns and entrance list, the room list
  (each room's `ROM_FILE`), the ways between rooms, the static collision (every room's, one `CollisionHeader` from
  `modelkit.collision()`, with a real camera list, one a room: the camera reads it unchecked; the water boxes), the
  light, the exits, no skybox, and a cutscene list of Player's own global cutscenes only (`scenekit.PLAYER_CUTSCENES`,
  the ocarina, an item got or shown, a bottle, the moon's warp pad, a transformation, death, revival and the song warp,
  chained in the game's order from each spawn's head, `PLAYER_CUTSCENE_HEAD`), which the game must be given
  (`CutsceneManager_Init` is only ever called by that command, and without it the scene before's list, freed with it,
  would be read for the entrance's cutscenes; `Play_AssignPlayerCsIdsFromScene` reads Player's from the spawn's head,
  and with none the Song of Soaring's warp, `En_Test7`, kills itself as it's made and leaves Link held for good: seen
  played in the Temple of Time). Each room's (`<name>_room_NN.c`, segment 3) is its header (its kind, no skybox, its
  time speed, echo), its shape (one opaque display list), its objects and its actors: the clock, `En_Test4`, first in
  every room (`scenekit.room_actors`), so the days turn and the moon falls inside, and no room's list is empty. A room's
  list command zeroes the half-day the game's actors read (`actorCtx.halfDaysBit`, `Scene_CommandActorList`,
  `z_scene.c:185-189`) and only the game's pass over a list with an entry gives it back (`Actor_SpawnSetupActors`,
  `z_actor.c:2557-2591`): in a room with an empty list every half-day test fails, a loading hall killing itself on its
  first update (`z_en_holl.c:151-159`) and a wooden door reading shut with a message that doesn't exist
  (`z_en_door.c:511-536`), so the room past the hall never loads. Where a clock is up already (the game's own in a
  dungeon, spawned as the scene starts, `z_play.c:2319-2322`; the first room's in a scene's later rooms) the list's goes
  at once: the clock is one of a kind (`EnTest4_Init`, `z_en_test4.c:339-341`). Everything is global and nothing const:
  the header must be the file's first byte (the game runs it from the segment's start), and IDO lays a file's data out
  in the order it's defined but puts what's const after it. The generator refuses what the game can't take: no rooms or
  spawns, too many (32 rooms, 32 spawns, 31 exits), a floor taking an exit past the scene's, a light past its one, a
  spawn with no floor under it or standing on an exit's floor (Link would leave as he came), and collision past what the
  game's static collision has room for (`BgCheck_Allocate`'s 0x23000 bytes, less its lookup table and the solid actors',
  in nodes, one for each polygon in each of the 16 x 4 x 16 cells its box touches); and with several rooms, a way
  between rooms of a kind the kit hasn't got, its rooms not two of the scene's (a hole or a hall joining a room to
  itself), the floor either side of it not its room's or an exit's (but beyond a door out), past the game's 48, a room
  no spawn's room reaches through them (a hole only down), a polygon's camera past the rooms', a water box's room past
  them, and a spawn over no floor of its own room's.
- **Several rooms.** A scene's rooms are a list (32 at most), each its own file, drawn only while it's loaded, and
  joined by the ways between them, `Door`s of the description, which the scene file lists as the game's transition
  actors (`SCENE_CMD_TRANSITION_ACTOR_LIST`, `play->transitionActors`): a `door` (the game's wooden door, `En_Door`,
  open every day), a `shutter` (a dungeon's sliding door, `Door_Shutter`, the generic one from `gameplay_keep` in a
  scene of the mod's; plain, or barred until the room it faces is cleared, `lock="clear"`, or until a switch flag is
  set), a `hall` (a loading hall's dark plane, `En_Holl`), an `opening` (`En_Holl`'s invisible kind: an open doorway,
  the room ahead loaded 100 units out) or a `hole` down to a room below. Each has a place, the way it faces and its
  rooms, (the room behind it, the room it faces): the game's `sides[0]` and `sides[1]`, its local -z and +z, from
  which Player and `En_Holl` pick the room to load (`Player_ActionHandler_1`, `EnHoll_VisibleIdle`), and the game
  sizes the room buffer from the rooms they join, two at once (`Room_SetupFirstRoom`). A hall loads the room ahead and
  makes it the current one as Link comes within 150 of its middle, makes the room behind the current one again while
  he's past its middle, and finishes the change 150 beyond it (`z_en_holl.c:146-217`): the room number is the room
  ahead's once he's through, not at the hall's middle. A door's and a shutter's
  doorway (`scenekit.DOORWAYS`, the size of the door's model: 60 by 100 for `En_Door`'s, 80 by 110 for the shutter's)
  is walled in the collision by the generator, both ways, as the game's doorways are (Player leaves walls out while he
  goes through a door: `Player_Action_36`'s bgcheck flags): a face 20 out on each side of the door's plane
  (`Door.wall`). A description cuts the hole in its rooms' own walls on the door's plane, to its model's size
  (`tools/check_scenes.py`: none of theirs inside it, one just beyond each side and above), and the generator stands
  those walls apart (below).
  Walls back to back: the game pushes Link off any wall within his radius from either side of it
  (`BgCheck_SphVsStaticWall`: a polygon with `|planeDist|` up to his radius moves him by the radius less it, from just
  behind it too), so two faces on one plane facing opposite ways (two rooms' walls at a way, a doorway's two faces)
  shoved him through into the next room (the trial's fight room did). A description writes its rooms' walls on a way's
  plane, as the template does; the generator stands them apart (`Scene.stood`: each room's wall faces on the plane of a
  door, a shutter, a hall or an opening `scenekit.WAY_WALL / 2`, 20, back into its own room, the doorway walled round
  between them in their colour and surface, the moved wall's other ends closed where the room's own faces don't, as
  where a doorway of the room's is beside it, a door's and a shutter's closed doorway two faces as far out), a wall 40
  thick as the game's own doors stand in (their faces 20 to 30 out); `Scene.way_wall_errors` (check_scenes.py) fails a
  moved wall's end left open, a slot into the hollow wall (each point it tries is tried only against the faces whose
  box can hold it, with `_on_face`'s own arithmetic, and every point between points one face holds well inside its
  tolerances is on that face too, so a run of an edge's points whose corners one face holds is passed whole: the same
  answers as trying every point on every face, `tools/test_scenes.py` holding the faces' finder to `_on_face`; a
  six-room scene's in a tenth of a second, a quarter in the browser's Pyodide, so the Zelda maker checks a project's
  scenes as it's edited). A room drawn by an imported model is left as it was made,
  and `Scene.check` refuses its wall on a way's plane (the model stands it back itself). The way stays on its plane (a
  door offers itself 50 out: the human stands 34 off it, the Fierce Deity 47). Anywhere else, two walls facing away from each other stand
  `scenekit.LINK_PUSH` (37: the Fierce Deity's wall radius, 27, the largest of `sPlayerAgeProperties`, and a frame of
  the fastest run, 10, his boots' `R_RUN_SPEED_LIMIT`) apart or more: `tools/check_scenes.py` fails two wall polygons
  of a scene's collision facing opposite ways, overlapping on their plane and closer than that, with their rooms and
  where (`tools/test_scenes.py` tries it, and the generator's ways, with no ROM; the trial route's "walls back to back"
  steps press Link into the wooden door's and the niche shutter's walls from both rooms). A lock is one-sided, as the game's: a shutter bars only from the room it faces
  (`DoorShutter_SetupDoor`), so a fight's door faces into the fight. A door whose rooms are one, with an exit's floor
  in front of it, leads out of the scene (`Player_Door_Knob` reads the floor beyond). Halls and doors are numbered in
  the list, which the game marks as it spawns them (a negative id), so the list's RAM copy is the scene file's, read
  once a visit as everything else of it.
- **A camera a room.** The scene's camera list has one setting for each room (`Room(camera=...)`, or the scene's, or
  the one the game gives the room's kind: `CAM_SET_DUNGEON0` in a dungeon's, `NORMAL0`, `ROOM0` indoors), and every
  polygon of a room's collision names its room's unless a part says otherwise. Going through a door the game's door
  camera runs (each side's camera index -1).
- **Water.** A `Water` (its surface's height, two corners, its room or every room) is a water box of the collision:
  swimming, diving and wading are the game's; the model draws its surface.
- **Paths** (6.4). A `ScenePath` (its points, in the order they're walked, each over a floor) is a path of the scene's
  path list (`SCENE_CMD_PATH_LIST`, in the description's order: path n is the walk a person's hours name with
  `MODPATH_SCENE(n)`), written after the list so a reader of the list stops where its points begin: see [People's
  hours, paths and shops](#peoples-hours-paths-and-shops). The scene template has a stand-in walk down its first hall.
- **A dungeon's rooms.** `ROOM_TYPE_DUNGEON`: the game spawns the clock as the scene starts (the list's own, first in
  every room's, goes at once), the camera is a dungeon's, and the scene's sub-keep is `GAMEPLAY_DANGEON_KEEP` for the
  game's dungeon actors that need it (`Obj_Switch`, ...). A dungeon's switch, chest and clear flags are the scene's
  own, saved as any scene's (its scene id's), and its line's cycle flags (`PERSISTENT_CYCLE_FLAGS_SET`) keep the ones
  that must survive the Song of Time, as the game's temples do. Its restrictions are the game's dungeons',
  `RESTRICTIONS_NONE`. Still no small keys or dungeon map: a lock is a switch flag. A room's puzzle is the kit's, in
  its own actor list (a `Place`): 5.3's pieces (`ACTOR_OBJ_MOD_SOLID`, `MODSOLID_PARAMS` by name), a 5.2 event (its
  params a number), the game's own actors with their objects; a fight is the game's (enemies and a shutter barred
  until the room's cleared) or a room boss on `ModBossRoom`, whose doorways are the scene's transition list, as in
  the game's dungeons. Every room has an actor list, never an empty one (the clock first): without one, the room
  before's would be read again at the next dawn, and an empty one leaves the half-day at 0.
- **In the ROM.** `spec/mod_scenes.inc` (written by `gen_scenes.py --spec`) has a compressed segment per scene file,
  `number 2`, and per room, `number 3`, named as the scene table names them (`SEGMENT_ROM_START(mod_x)`, the room
  list's `ROM_FILE(mod_x_room_NN)`), after everything else so no vanilla file moves. The decomp's Makefile doesn't
  know the game's scene tables include the list, so `scripts/build.sh` rebuilds the three files that hold its lines
  (`z_scene_table.o`, `z_parameter.o`, `z_sram_NES.o`) before every build, and the three that hold and read the region
  rows (`z_inventory.o`, `z_scene.o`, `z_kaleido_map.o`).
- **In and out.** Link comes in through a door a place line puts in a room of the game's (`MODPLACE_DOOR`, its exit
  from 0x40, `--to MOD_X,0`) with `MODPLACE_WAY_BACK`, which marks the respawn data as he goes through it, and goes out
  over a floor whose exit is the way back (0xFFFF), out in front of the door he came in by (see
  [Places](#places-the-scene-additions-table)). The respawn data isn't saved, so a scene reached any other way leads
  out to a fixed entrance instead, and `tools/check_scenes.py` refuses a place line leading into a scene with a way
  back that isn't such a door. Its title card is its line's text (`MOD_SCENE_TEXT_X_TITLE` in
  `src/mod_scene_titles.h`, a message), shown as Link comes in by a spawn that asks for it (0x4000 in its entrance's
  flags, with a black fade in and out).
- **The world map's region.** The pause screen's world map puts Link's face on the region whose row of
  `gSceneIdsPerRegion` (`src/code/z_inventory.c`) has the scene he's in (`KaleidoScope_DrawWorldMap`, its "Find the
  region" loop), and a scene's `SCENE_CMD_SET_REGION_VISITED` marks that region visited as he comes in, clearing its
  clouds from the map (`Scene_CommandSetRegionVisitedFlag`). A scene in no row gets no face: the loop's fallback asks
  the respawn data's scene (the door Link came in by), but compares it only with each row's first scene (Termina
  Field's, Zora Hall's...), so a door in South Clock Town finds none. So a scene's region is its description's
  (`Scene(region="REGION_CLOCK_TOWN")`, one of `scenekit.REGIONS`, the decomp's `RegionId`, or None), never a field of
  its line (the line stays the game's six fields): `gen_scenes.py --regions` writes `src/mod_scene_regions.h`, each
  region's scenes (`MOD_SCENES_IN_REGION_*`) and how much longer every row is for them (`MOD_SCENE_REGION_EXTRA`, the
  most in one region: Clock Town's row, the game's longest, is full at 27); the patch puts each region's macro before
  its row's end (0xFFFF) and the rows' length in both `z_inventory.c` and the array's `extern` (`z64inventory.h`,
  which includes the header). With no scene in a region every macro is empty and the rows 27, so the table is the
  game's to the byte; a scene with one gets the command (the generator writes it only then). The two loops that read
  the rows (`z_scene.c`, `z_kaleido_map.c`) take their length from the `extern`.
- **Outdoors.** `Scene(outdoor=True, sky=0)` is under the game's sky: `SCENE_CMD_SKYBOX_SETTINGS(0,
  SKYBOX_NORMAL_SKY, sky, LIGHT_MODE_TIME)` and every room's `SCENE_CMD_SKYBOX_DISABLES(false, false)` (the sky and the
  sun drawn). The game has one sky, its textures its own files (`Skybox_Setup` loads `d2_cloud_static`, `d2_fine_static`
  and their palette by itself), so a scene names no skybox file; what changes is the sky config, the command's third
  byte, which `Environment_Init` makes `SKYBOX_CONFIG_<n * 3 + the day>` for 0 to 3 and its own for 4 to 10 (0: clear
  the first two days, clouded the third). An outdoor scene's light is a `DayLight` unless it names one: four `Light`s
  (dawn, day, dusk, night; the mod's own colours when not given) laid out as the game's 20 light settings
  (`sTimeBasedLightConfigs`: the first day reads 0 to 3 and 12, the second 12 to 16, the third 16 to 19, a water box's
  light configs 4 to 11; setting n is the time of day n % 4), which the game blends by the clock, the sun's direction
  moving with it (`Environment_UpdateLights`; a setting's directions aren't read). Fewer than 20 would leave the second
  and third days in setting 0's light all day (an index past the list falls back to 0). With a light through the day
  the rooms' models are drawn lit (`modelkit`'s `LIT_OPA`, the vertices' normals): the game binds its lights before it
  draws the rooms (`Lights_BindAll` before `Scene_Draw` and `Room_Draw` in `Play_Draw`), so dusk and night fall on them;
  with one `Light` they keep its light baked in. Its sub-keep is `GAMEPLAY_FIELD_KEEP` (the game's outdoor actors'),
  its rooms `ROOM_TYPE_NORMAL` with the clock in each. Weather isn't the scene's: the game's rain and fog are actors
  (`En_Weather_Tag`, a `Place` like any) and the sky config's clouds.
- **Animated materials.** A part of a room's model may be an animated material instead of a colour: a `Scroll` (a
  texture that flows, one of `scenekit.SCROLL_TEXTURES`, drawn by `tools/texkit.py`'s `surface_texture`: 32 by 32
  intensity, tiling, tinted by its colour, its alpha below 255 drawing it see-through after the solid faces, in the
  room's second display list; laid flat on each face from the side it faces, `modelkit.planar_uv`) or a `Pulse` (a
  colour going round a few, on untextured faces). The scene file lists them (`SCENE_CMD_ANIMATED_MATERIAL_LIST`,
  `play->sceneMaterialAnims`): the game runs the list every frame only with the draw config
  `SCENE_DRAW_CFG_MAT_ANIM` (`Scene_DrawConfigMatAnim`), each entry setting a segment (8 to 0xD, six at most:
  `AnimatedMat_DrawMain`, the last entry's segment negative) that the room's display list calls where the part's drawn:
  a scroll's moves the texture (`Gfx_TexScroll`, its speed in quarter texels a frame, kind 0), a colour's sets the
  primitive colour between its keyframes (kind 3, `AnimatedMat_DrawColorLerp`). The draw config is the line's own
  field, so `kit.py scene-files` sets it from the description (`SCENE_DRAW_CFG_MAT_ANIM` with materials, the default
  without), and both the generator and `check_scenes.py` refuse a line and description that disagree. A texture is in
  each room file that draws it (1 KB), so nothing in a room names another file's data. They run by the game's frame
  count (`play->gameplayFrames`), which goes on in a time stop, so they keep moving then, as the game's own scenes'
  water and lava always have: nothing of the mod's runs for them.
- **Still textured materials.** A part may instead be a `Tiled` (one of `scenekit.TILED_TEXTURES`: rock, strata, roots,
  sinew, bone, mire, masonry, glyphs, tiles, planks, grass, bricks, cobbles, hexes, mosaic, knots, plates, scales,
  crystal, bark, ivy, weave, sand, snow, drawn by `tools/texkit.py`'s `tiled_texture`: 64 by 64 four-bit intensity, tiling, laid flat on
  each face from the side it faces like a scroll's; each drawn once a run, its noise's lattices worked out once and
  the noise most of them start from shared, the twenty-four in about 0.8 s in CPython). It doesn't move, so it takes no segment of the six: the scene's
  file holds each texture once (2 KB, segment 2, loaded with the scene) and every room's display list loads it from
  there before its parts, so rooms share it. Its colour multiplies the texture, scaled by the texture's mean
  (`texkit.tiled_mean`) so the part comes out the colour asked on average; drawn unlit, the room's baked light shades
  it, drawn lit (a `DayLight`), the game's lights do. The caverns' rock, roots and bones are these.
- **Cutscene layers: left out.** The game's alternate headers (a scene's setups, chosen by the entrance's layer or a
  cutscene's index) each repeat the spawns and every room's actors and objects for a story stage, and their cutscenes
  are the game's scripts (`SCENE_CMD_CUTSCENE_SCRIPT_LIST`). The mod's cutscenes are the kit's director's
  (`ModBossCs`, run by an actor, never a manual cutscene: `check_kit_calls.py`), and a room that changes with the
  story is the kit's job too (an event or a piece that asks a flag, `ModCond`, in the room's list), so a scene of the
  mod's has one layer, the base header, and an entrance into it layer 0.
- **What a scene of the mod's hasn't got, and what still works.** No map data: the minimap does nothing (`MapDisp` is
  set up only by that command, and cleared at every scene's end), and the pause screen shows the world map (Link's face
  on its region, above, or none). No dungeon map, compass or small keys
  (those belong to the four temples and nine dungeon scenes by id, and a locked door would take another dungeon's
  keys): a lock is a switch flag. Tatl's hints don't ask the scene. Inside, a void-out puts Link back at the spawn he
  came in by (its respawn point is set as he comes in), a game over's continue does too, the Song of Time and soaring
  leave it as anywhere, the Song of Double Time comes back into it, and dawn turns (the clock). There's no owl statue,
  so no save starts a file inside: a save keeps the owl's entrance, never the scene. A scene stays in the list once
  shipped, all the same.
- **Checked without a ROM** (`tools/check_scenes.py`, and check.sh): every line's name and ids are the mod's and fit,
  its title names a message, its description makes a scene and its files are the generator's (each a `check_generated`
  line) and in the ROM layout, nothing in `src/scenes/` or `tools/scenes/` without a line, every exit is the way back or
  a spawn its scene has, the way in as above (and an exit of another scene of the mod's leading in only from one whose
  own way out is the way back too: the respawn data holds through the mod's scenes, which nothing but those doors and a
  grotto writes), no grotto (but the scene-exit kind) or owl statue in a scene whose way out is the way back, the
  rooms and the ways between them as the generator checks them, and no two walls back to back closer than Link's push
  (`scenekit.LINK_PUSH`, above). Then the objects: each scene and
  room file loads only `.data`, its header at offset 0, names only segments of the spec's, and links on its own (the
  spec's segments made into a linker script by the decomp's own `mkldscript`, as the build makes it, and linked: each
  header at its segment's start, each scene's room list on its rooms' ROM addresses, and the linked header read as the
  game runs it: a camera list, its spawns in its rooms, every way between rooms joining two of them, every room joined
  to a spawn's). And the tables: with the template's stand-in scene (`tools/kit.py templates` writes a list with it, and
  the game's `z_scene_table.c` beside it), `z_scene_table.c`, `z_parameter.c` and `z_sram_NES.c` compile with it (GCC
  and IDO), and preprocessed, its line is at its ids in `SceneId`, `gSceneTable` (naming its segment), `EntranceSceneId`
  and `sSceneEntranceTable` (naming its spawns); with the mod's own list, the game's lines are where they were. The
  regions the same way: an outdoor stand-in in Clock Town's region (`new-scene --outdoor --region CLOCK_TOWN`) with
  `z_inventory.c`, `z_scene.c` and `z_kaleido_map.c` compiled with it, and `z_inventory.c` preprocessed: each scene in
  its region's row before its end and in no other, the rows as long as they need (the mod's own list: 27, the game's).
  The linked header is read for 5.4c's commands too: the sky none or the game's one, a light through the day with its
  20 settings, the animated materials' list ending inside the file with segments and kinds the game has. And each
  room's linked header: an actor list inside its file, with an entry, the clock first. check.sh links each scene on its
  own, never the whole ROM: a build
  does (CI's, or `scripts/build.sh` with your ROM: README.md, "Install").
- **Its files as bytes, without a compiler** (the binary backend). `scenekit.scene_files(scene, names,
  room_vroms=None)` gives a scene's files as the game's bytes: (its scene file, [each room's]), byte for byte what the
  build makes of the same description, so a program that can't run IDO (the Zelda maker's makerkit, in a browser under
  Pyodide) writes the files the build would. It's `tools/binkit.py`, an assembler for exactly the C that `scene_c` and
  `room_c` write on modelkit's and texkit's output, so the C stays the one source and the bytes can't drift from it: a
  small preprocessor (`#define`, macros expanded as C does, `##`), C's integer constant expressions (the usual
  conversions, casts, signed and unsigned shifts, addresses kept as relocations), the game's data types
  (`binkit.TYPES`, as their headers have them) and initializers as C reads them (brace elision, a union's first member,
  zeros after the last), laid out as IDO 7.1 lays out `.data` (measured: each object in the order it's defined, at its
  type's alignment but never less than 4, the file padded to 16), linked at segment 2 and 3 with a room's references to
  the scene file's textures resolved. The display list macros are `binkit.GBI`, the decomp's `include/PR/gbi.h` for
  F3DEX2 as text (the microcode's: fixed); every other name and macro (`ACTOR_*`, `OBJECT_*`, `NA_BGM_*`, `CAM_SET_*`,
  `SCENE_CMD_*`, `VTX`, `ROM_FILE`, `SURFACETYPE0`, `MODSOLID_PARAMS`, `MODENEMY_PARAMS`...) is the caller's `names`,
  `scenekit.scene_names(decomp)`: the tables and `SCENE_NAME_HEADERS`'s headers read, a number each (only where the
  number keeps its C type: `1u` stays a macro) or a macro's parameters and body, so nothing reads a file at run time.
  The Zelda maker's runtime carries them in its manifest (`scene_names`, maker/README.md, "Building the runtime"),
  each number checked against IDO's and its four halls, written with them, against the built ROM's files. A
  name, macro, type or construct it doesn't know is an error naming it, never a guess: a new construct in the C goes
  into binkit (or a header into `SCENE_NAME_HEADERS`) before a scene uses it, and check.sh says so. The room list's ROM
  places are the caller's (`room_vroms`), or zeros put in later with `put_room_vroms` (the maker places its files).
  A scene of another game's pieces (`ForeignScene`) is C only, and so is a room drawn by an imported model until a
  check covers one (its macros, the palette loads among them, are in `binkit.GBI`). `tools/check_scene_binary.py`
  holds it to IDO on every check: the template's scenes, the trial's three, the maker runtime's four stand-in halls and
  `tools/test_binkit.py`'s scene with every part (each kind of way but the hole, Tiled, Scroll, Pulse, water, a day's
  light outdoors with a sky and a region and a baked light indoors, paths, an actor's cutscenes, half-days, the kit's
  params macros), compiled and linked as the build does, then compared; `--gbi` holds `binkit.GBI` to the decomp's
  header, and `--build` a built ROM's files to the backend's (printing only "equal" or where they first differ).
- **A time stop wins.** Nothing of a scene runs on its own: the clock is an actor a time stop freezes as
  anywhere, and the room's actors are actors.
- **A scene of another game's pieces** (phase 5: the Temple of Time). A `ForeignScene` description: its scene file's
  and rooms' contents (the collision, the light settings, the rooms' lists and textures) are pieces of Ocarina of
  Time's ROM, each filled by the patcher into the hole that ends its file ([the fill](#pieces-of-other-games-the-fill));
  what's around them is the generator's, as for any scene of the mod's: the scene's header (its collision and light
  settings pointing into the hole, `LIGHT_MODE_SETTINGS`, no sky), each room's (its echo and time speed, its shape's
  entries pointing at its piece's roots, its objects, its actors after the clock), the spawns, the exits, the halls
  between its rooms (its own walls are the piece's), its paths and its animated materials (`ForeignTint`: a colour of
  one key on each segment 8 to 0xD the lists call, what the other game's draw config set there; nothing is baked).
  The other game's coordinates are kept, so every place in it is a place on the piece's floors: `tools/kit.py oot
  scene SCENE_X --check` checks the description's spawns, landmarks, exit floors, ways and paths against the user's
  ROM. Its spawns and named spots are named (`Spawn(name=)`, `Landmark`), and `src/mod_scene_names.h`
  (`gen_scenes.py --names`) defines each (`MOD_<SCENE>_SPAWN_<NAME>`, `MOD_<SCENE>_LANDMARK_<NAME>_X/_Y/_Z/_ROOM`; an
  actor's place another aims at, `Place(name=)`, `MOD_<SCENE>_PLACE_<NAME>_X/_Y/_Z/_ROOM`), so the code and the play
  test name them, never a number. It's never entered without its pieces: the fill's `onSceneEnter` row turns its
  entrance into `MOD_FOREIGN_WAY_OUT` first. Its holes are counted apart from the scene's own bytes by
  `tools/check_sizes.py`.
- **The trial build.** The normal build's scenes are its own; `tools/kit.py trial` appends the trial's after them, and
  writes a trial into a checkout that's built and thrown away (the CI build's `trial_scene`, `MOD_TRIAL=1
  scripts/build.sh`), with the kit's own commands as a user runs them: an event (`new-actor --kind event`), the
  template's scene as `new-scene` writes it (the Trial Hall), a dungeon of four rooms (`new-scene --rooms 4 --dungeon`,
  its description then `tools/trial/mod_trial_dungeon.py`, written with `scene-files`: a loading hall, a wooden door, a
  shutter barred until its room is cleared, a floor switch, a gate and the event in a puzzle room, three Keese, a pool,
  a camera a room, exits into the hall and the field, Clock Town's region), an outdoor field (`new-scene --outdoor
  --region CLOCK_TOWN`, then `tools/trial/mod_trial_field.py`: under the sky with a day's light, a pond with flowing
  water (shallows along its west side, `SHALLOWS`: Mario's wading), ember paving and a glowing stone, its line's draw config set by `scene-files`; and two imported models, a crate
  drawn by a prop of its own and a statue that is an object of the mod's own: see
  [Imported models](#imported-models-and-objects-of-the-mods-own)), and a door into the dungeon
  (`new-place door --any-layer`) in South Clock Town. The door's spot is read from the user's extracted ROM (numbers
  only, into the door's line): the first of a few spots in front of where Link comes out of the Clock Tower (spawn 0)
  whose ground is flat, dry, no exit and at his height under the whole door and a step either side of it, with no wall
  near it or between it and him, and no actor, door or spawn of the scene's lists close by (then the same less
  strictly). The build's patch and artifact have names of their own (`mm-mod-trial.bps`,
  `mm-mod-TRIAL-patch`) and its summary says where the door is (`out/trial.md`). check.sh runs the same
  command into a copy of the mod and a clone of the decomp (the patch applied) and checks what it wrote. The clone has
  no `extracted/` (git leaves it out), so with the ROM extracted in this checkout's decomp, `kit.py trial --rom-from`
  reads the door's spot (and the arrival's) from there and `check_places.py --rom-from` checks the trial's real lines
  against the scenes (the DOOR rule among them; check.sh says which spot it used), never a link or copy into the
  clone; without it (CI's checks), a stand-in spot for the door.

## Imported models, and objects of the mod's own

*The rules for adding one (what it's built on, and what it never does) are adding-things.md, "An imported model"; this
section is how it works.*

The mod's own models are built from primitives in Python ([The generators](#the-generators)). A model made in Blender,
or anything that writes OBJ or glTF 2.0, is imported into the same output instead, and a big one, or one several actors
share, can be an object of the mod's own, loaded into the object space as the game's own objects are (6.6).

- **The user's files.** A model's files are the user's own, in `assets/models/<name>/`: an OBJ with its MTL and PNG
  textures, a `.gltf` with its `.bin` and PNGs (or `data:` URIs), or a `.glb` with everything inside. Never anything
  of the ROM's. They stay in the mod: `scripts/setup.sh` copies the rest of `assets/` into the decomp but not
  `assets/models/` (the decomp's Makefile takes every PNG under its `assets/` for a texture of its own, its format read
  from its name by ZAPD, and fails on a model's), and nothing of them reaches the ROM but the C the importer writes.
- **The readers.** `tools/modelio.py` reads them with the standard library alone (`json`, `struct`, `zlib`): OBJ (its
  objects, positions and the `v x y z r g b` vertex colours some exporters write, texture coordinates turned to
  glTF's, normals, faces of any size fanned into triangles) and MTL (`Kd`, `d`/`Tr`, `map_Kd`, `illum 0` as unlit);
  glTF 2.0 (the node tree with its transforms, meshes' positions, normals, `TEXCOORD_0`, `COLOR_0`, `JOINTS_0` and
  `WEIGHTS_0`, triangles, strips and fans, sparse accessors, materials' base colour and texture, alpha mode, cutoff,
  double-sided and `KHR_materials_unlit`, samplers' wrap and filter, skins and animations; its base colour factor and
  `COLOR_0` are linear, as Blender writes them, and turned to sRGB, as they're displayed and the game draws them,
  `modelio.srgb`: the texture's PNG is sRGB already); PNG (every colour type and depth, interlaced or not, with
  `tRNS`). Its `Asset` is the same whatever the format: `materials`, `images`,
  `meshes`, `nodes` (`world(i)`), `roots`, `skins`, `animations`, and `triangles()` (every face in the scene's space,
  with its object's name, material, and each corner's position, normal, texture coordinate and colour). It refuses,
  naming the file and what: a JPEG or a missing texture, a glTF needing an extension it doesn't read (Draco), an
  accessor past its buffer, an OBJ index past its list, a file it names (an MTL, a texture, a glTF's buffer) outside the
  model file's own folder (through `../` or an absolute path, as Blender writes for a texture outside the folder it
  exported to: it wouldn't be in the repository, and could be the ROM's), a glTF uri of another scheme than a file's
  or `data:` (a file's is percent-decoded: a space is `%20`). `tools/check_objects.py` reads every description's file
  so, so an edited MTL or glTF can't get past it. `tools/modelio.py <file>` prints what a file has.
- **The description.** `tools/models/<name>.py`'s `model()` returns a `modelkit.Model`: its file, its scale (world
  units a unit of the file: 10 by default, fast64's, so Link is about 4.4 units tall in Blender), its axes (glTF and
  Blender's OBJ export are +Y up with the front +Z, as the game's actors; `"z_up"` turns a Z-up file), where it goes
  (`output`: `"overlay"` for an actor's own model, `"object"`, `"solid"` or `"room"`), its collision, and each
  material's `ModelMaterial` by its name in the file: its texture's format, lit or not, alpha (`"opaque"`, `"cutout"`,
  `"blend"`), double-sided, colour, filter, wrap, and for collision its surface preset (and a room's extras). Anything
  left `None` is the file's. `tools/kit.py new-model` writes it from `tools/templates/model.py.in`, with what the file
  has (`modelio.describe`) in its docstring and a line for each of its materials.
- **What it becomes** (`modelkit.imported`, `imported_dl`, `imported_c`). Model units are world units x 10 for an
  actor's and a piece's (vertices are whole numbers: a tenth of a world unit at the finest; the actor's scale is the
  file's `<NAME>_SCALE`, 0.1) and world units for a room's. Faces are triangles in batches of at most 32 vertices
  (the RSP's buffer), each vertex loaded once a batch. Each material sets itself up after the game's setup display list
  25 (two cycles, fog): its render mode (`G_RM_AA_ZB_OPA_SURF2`; a cutout's `G_RM_AA_ZB_TEX_EDGE2`, whose texture's
  alpha cuts holes; a see-through one's `G_RM_AA_ZB_XLU_SURF2`, in `<Name>XluDL`, drawn in `POLY_XLU_DISP` after the
  solid faces), its combiner (texture x shade x its colour, alpha texture x its colour), its geometry (lit by the
  game's lights through the vertices' normals, or unlit with the file's vertex colours, which win: the N64 has one or
  the other in a vertex; no culling when double-sided) and its texture, loaded whole (`gsDPLoadTextureBlock`, `_4b`)
  with its palette (`gsDPLoadTLUT_pal16`, `_pal256`, the look-up turned off again after), wrapped, mirrored or clamped
  and filtered as its sampler says. A texture's format is its description's or the most faithful that fits one load
  (`texkit.choose_format`: grey ones I8, I4 or IA, always IA on a cut-out or see-through material, an I texel's alpha
  being its brightness; coloured ones CI4 with 16 colours or fewer, else RGBA16, else CI4
  quantized; RGBA32 for a small one with soft alpha), encoded by `texkit.encode_texture` (RGBA16, RGBA32, CI4 and CI8
  with an RGBA16 palette, quantized by median cut past its colours, I4, I8, IA4, IA8, IA16). Texture coordinates are
  texels x 32 (S10.5), half a texel back with bilinear filtering (the RDP samples texel n at n, a GL viewer at n + 0.5),
  each face's moved by whole textures towards 0.
- **What it refuses**, each naming the face's object, the material or the texture: a texture that isn't a power of two
  each way (4 to 1024), a row under 8 bytes, or past one load of TMEM (4 KB; 2 KB with a palette), a corner past a
  vertex's s16 in model units, texture coordinates past what a face holds (1024 texels), a texture with no texture
  coordinates, I4 or I8 named for a cut-out or see-through material (their alpha is their brightness), a collision
  material that isn't a surface preset and has none in its description, an actor's or a piece's collision past 64
  polygons (the scene's solid actors share 544), a description's material the file doesn't have (a typo, or Blender's
  rename to `Planks.001`), a colour that isn't 0-255 whole numbers, a `lit` or `double_sided` that isn't True, False or
  None.
- **Collision.** The faces of a model's objects named `collision` (or `collision.001`, `collision_walls`) are never
  drawn: they're its collision, `modelkit.collision`'s, each material's name a surface preset (`stone`, `wood`,
  `grass`, `stone+hookable`...) or its description's `surface`. `collision="model"` makes the drawn faces the
  collision too.
- **Where it goes.** An actor's own model (`"overlay"`): `src/overlays/actors/ovl_<Actor>/<name>_model.inc.c`, its
  data static (`s<Name>DL`, `s<Name>XluDL`, `s<Name>Col` when it has collision, `<NAME>_SCALE`), which the actor
  includes and draws: `tools/kit.py new-actor ... --model <name>` writes one that does (`Gfx_SetupDL25_Opa`, the matrix
  Actor_Draw set, its display list; then the same in `POLY_XLU_DISP`). An object of the mod's own (`"object"`, below).
  A solid piece's shape (`"solid"`): `tools/gen_solid_pieces.py`'s `SHAPES` names it (`imported_shape("<name>")`), and
  the kit's overlay draws it after the pieces' own material (its sections set themselves up; see-through faces are
  refused, a piece being drawn with the solid ones). A room (`"room"`): a scene's description takes
  `imported_room("<name>")`'s parts and collision into a `Room`, and the room's file draws its sections after the
  room's own parts and animated materials, lit by the scene's light through the day or with the scene's light baked
  into its vertices (`Light.shade`), its textures in the room's file.
- **Objects of the mod's own.** `src/mod_objects.def` is a line each, `DEFINE_MOD_OBJECT(object_mod_<name>,
  OBJECT_MOD_<NAME>)`, append only: a line's place is its id, from 0x283 after the game's last (`OBJECT_GI_MASK13`),
  which actors' profiles and rooms' object lists name. `src/mod_object_table.h`, included at the end of
  `include/tables/object_table.h` (the patch's one line there), makes each a `DEFINE_OBJECT` of the game's table: the
  `ObjectId` enum (`OBJECT_ID_MAX` grows: the game reads it only as a bound, and `EnSob1` as its "none") and
  `gObjectTable`'s entry, naming the segment of its name (the decomp's Makefile doesn't know the game's object table
  includes the list, so `scripts/build.sh` rebuilds `object_table.o` before every build, and `z_actor_dlftbls.o`, which
  holds the actor table's lines, likewise: a new object or actor is in a ROM built over an earlier build). Its file,
  `src/objects/object_mod_<name>/object_mod_<name>.c`, is the importer's, all of it global and named after it
  (`gMod<Name>DL`, `gMod<Name>XluDL`, `gMod<Name>Col`...: every segment is linked into one ELF, so no name may be
  defined twice: `new-model --object` refuses a name whose globals another object's or the mod's would share,
  `import_model.object_clash`: `pot_2` and `pot2` are both `gModPot2`, `door`'s `gModDoorXluDL` is `door_xlu`'s list,
  `object_mod_katana`'s `gModKatanaDL` an object `enma`'s), with its header (`.h`: what an actor uses, and
  `OBJECT_MOD_<NAME>_SCALE`), and `spec/mod_objects.inc` links each at segment 6 (`number 6`), compressed (the game
  loads an object whole), at the very end of the ROM. So its addresses are 0x06xxxxxx, and the game does the rest as for
  its own: an actor whose profile names the object is refused by `Actor_Spawn` until the object has a slot
  (`z_actor.c:3531`), waits in its Init for the load (`:2613`), is killed whenever the object isn't loaded (`:2645`),
  and is drawn with segment 6 pointed at it (`:2840`). The object is asked for by a room's object list
  (`scenekit.Room(objects=[...])`: the game's own loading), by a place line (its object is its actor's profile's,
  `ModObject_Request`), or by whatever spawns the actor, with `ModObject_Request` first and `ModObject_Ready` before the
  spawn. This is the one exception to "every actor of the mod's is `GAMEPLAY_KEEP`" (230e826), in the template's
  comment.
- **A second build target.** A rig's description may build itself again into an object of its own, its own untouched:
  its `TARGETS` (`{"<object>": {"look": ..., "animations": (...), "without": (...)}}`, the Summoning scroll's the first
  boss and the second boss) names the object, the animations it keeps (in order), the limbs left out (their faces and
  lists dropped, the skeleton whole) and the look it's built in. `tools/import_model.py [--header] --target <object>
  <model>` writes it (`object_mod_<object>`, its `OBJECT_MOD_<OBJECT>_SCALE`, its limbs and animations as
  `gMod<Object>*`), always with its materials set up by themselves (no actor's setup list under it), and its line in
  `src/mod_objects.def` has no description of its own: `check_objects.py` finds the description that names it and checks
  every target has its line.
- **An object a generator writes, streamed.** A model built in Python can be an object too: its generator writes the
  file and header (`--object`/`--header`, each a `check_generated` line), its first line naming the generator in place
  of a description (`check_objects.py` takes either), its globals named after it as the importer's are. The first boss's
  three looks are (`tools/gen_first_model.py`: `object_mod_first`, `_first_flyer`, `_first_lower`, 0x283 to 0x285). An
  actor can also stream an object into a buffer of its own rather than ask the object space for it (`ModObjStream`,
  `src/mod_objstream.h`, as the disguise streams the game's characters): it stays `GAMEPLAY_KEEP`, its buffer is in the
  actors' heap only while it holds it, and it points segment 6 at the buffer before each part (`gSPSegment`). That's how
  the first boss draws his looks, only the one his phase is in (`BossFirst_UpdateLooks`): the object space in Termina
  Field has no room for the larger two and never gives a slot back, and isn't checked past its end, where a stream
  refused is tried again.
- **What it costs.** An actor's own model is in its overlay (its size budget, in RAM while the actor lives). An object
  costs ROM and, while it's loaded, the object space (1380 KB in most scenes, 35 slots, shared with the scene's own
  objects): no code, and nothing in the code segment (its mod part is unchanged by 6.6). In a full scene an object
  asked for isn't loaded, and its actor never comes: `tools/kit.py room SCENE_X` prints what each room's objects
  leave (bytes and slots, `scenekit.object_space`: gameplay_keep, the sub-keep, Link's, the list and Epona's where she's
  ridden, each 16-aligned, equal to the play test's reading of the object space's free bytes in the seven scenes it
  measures), and with the ROM extracted `check_places.py` refuses place lines whose objects together don't fit a room
  or leave the boss kit no slot.
- **What nothing uses changes nothing.** The list ships with the first boss's three looks only (the object table the
  game's 643 entries and those 3: check.sh compiles it and counts), and an actor's template draws a model only with
  `--model` or `--object`.
- **A time stop wins.** A static model is drawn by its actor's Draw (as every model of the mod's): nothing of
  it moves but what the actor's update moves, and a time stop stops that.
- **Checked by** `tools/check_objects.py` (the lists: every line's names and id, its description an object's, its file
  and header and nothing else in `src/objects/`, the spec's segments at 6; every description loads, its file in
  `assets/models/` and there, and what it goes into is there; and the objects: each one's file is data only, names
  nothing outside itself, every global its own and defined by no other object nor any other file built beside it, and
  links on its own at segment 6; the game's object table compiled
  with the lines holds each at its id), `tools/test_models.py` (the readers on models it makes, the encoders, the
  refusals), check.sh's generated-files check (every model's file is what its description makes of the user's file),
  the templates (an actor drawing an imported model, one drawing an object of the mod's own with the object and the
  game's table, a solid piece and a room made from a model, compiled), and the trial: its field has a crate drawn by a
  prop of its own and a statue that is an object of the mod's own, both made by `tools/trial/trial_models.py` and
  imported with the kit's commands, and the play test finds the statue's object loaded and both actors there.

What it can't do: the game's own models (ROM data); per-pixel lighting or normal maps; more than one texture a material
(only its first texture coordinates are read); vertex colours and lighting on one face (the N64's vertex has one or
the other), or vertex alpha (the fog uses it); a texture past one load of TMEM (split the faces it covers into
materials of their own, each a texture that fits); JPEG textures; morph targets. A model with an armature is a
skeleton and its animations ([the next section](#skeletons-and-animation)).

## Skeletons and animation

*The rules for adding one (what it's built on, and what it never does) are adding-things.md, "A skeleton and its
animations"; this section is how it works.*

A character that moves its limbs is animated by the game's own skeletal animation, `SkelAnime`, on a skeleton and
animations in the game's own formats (6.7): made in Blender (an armature, a mesh bound to it, its actions) and exported
as glTF, or built in Python as a rig. Every new character starts on it (`tools/kit.py new-actor` of a prop, item
action, person, enemy or boss writes a stand-in rig of its own, unless `--skeleton` or `--body` names one or `--plain`
asks for none); the companion and the first boss are rigs of their old generators' parts (`tools/models/stand_body.py`,
`first_body.py`); only a body of rigid parts with no skeleton (the boss template's `--plain` stand-in) poses on
`ModBossJoint` and `ModBossPose_Blend` (the body's overlay kit, `src/kit/mod_boss_body.inc.c`).

- **What the game does** (`include/z64animation.h`, `src/code/z_skelanime.c`). A flex skeleton
  (`FlexSkeletonHeader`) is a table of limbs (`StandardLimb`: its joint's place from its parent's, its first child,
  its next sibling, 0xFF for none, and a display list) with how many have a display list. An animation
  (`AnimationHeader`) is a frame count, frame data (s16) and a `JointIndex` (x, y, z) for the root's place and each
  limb's turn: an index below `staticIndexMax` is a value that never changes, one past it the start of a run read at
  the index plus the frame (`SkelAnime_GetFrameData`). The root alone moves; every limb sits at its joint's place and
  turns by its x, y and z (0x10000 a turn, applied Z, then Y, then X: `Matrix_TranslateRotateZYX`). `SkelAnime_Update`
  moves the animation a frame a game frame at speed 1 (20 a second), `Animation_Change` changes it (looping or once,
  blended from the pose it's in), and `SkelAnime_DrawFlexOpa` walks the limbs (each, its children, then its next
  sibling), writes each one's matrix that has a display list into a buffer at segment 0x0D in that order, and draws
  its display list with it loaded. So a limb's display list can load another limb's matrix (0x0D000000 + n x 0x40)
  for the vertices it shares with it, and the mesh bends without cracks: one matrix a vertex, the game's skinning.
- **The kit** (`tools/animkit.py`, shared like `modelkit`). A skeleton is its limbs (in that draw order, the root
  first), its faces by material (each corner on the limb whose matrix moves it) and its animations, sampled at 20
  frames a second. From a glTF (`animkit.Skin`): the file's skin (its first, or the one named), its meshes bound to it
  and the meshes parented to one of its bones (rigid on it), read by `tools/modelio.py`. Each vertex goes to its
  strongest joint (blended weights are rounded: a bend is shaped by the mesh's edge loops, as the game's own models'
  are). A limb's axes are the model's whatever the bone's in Blender: the vertices are kept as they were bound, each
  limb's place is its joint's bind position, and each frame a limb's turn is its bone's turn from where it was bound
  (the bone's world matrix times its inverse bind matrix) relative to its parent's, as Z, Y, X angles (of the two
  answers, the one nearest the last frame's: the game blends a component at a time). The materials, textures and
  texture coordinates are the importer's (`modelkit.imported`, given the bind pose). From Python (`animkit.Rig`): limbs
  of `modelkit` parts at their rest pose with a pivot each, and keyed poses (`Key(seconds, {limb: (x, y, z)
  degrees}, move=...)` for the root), eased between. A looping animation plays round(seconds x 20) frames (its last
  moment is its first again, as a cycle's keys end where they began); one played once round(seconds x 20) + 1.
- **What it writes** (`animkit.skeleton_c`, through `tools/import_model.py`). Each material's setup as a display list of
  its own (`<prefix>Mat<n>`, modelkit's: lit or unlit, opaque or cut out, its texture and palette), each limb's display
  list (the materials it draws, then its vertices in batches of 32, the other limbs' first, each group loaded after
  `gsSPMatrix` of its limb's matrix from 0x0D, its own last, then the triangles; its own matrix loaded again at the end
  if it changed), the limbs, their table and the header (`<prefix>Skel`), and each animation's frame data, joint indices
  and header (`<prefix><Anim>Anim`: a channel that doesn't change is one shared value). A limb whose vertices another
  limb loads gets a display list (an empty one if it has no faces of its own) so that its matrix is written. The
  numbers an actor uses go in a header: the limbs' enum (`<PFX>_LIMB_NONE`, `<PFX>_LIMB_<NAME>`..., `<PFX>_LIMB_MAX`, the
  joint tables' length and what a limb callback is given), `<PFX>_HEAD` when a limb is the head (one named head, or the
  description's `head=`), and `<PFX>_SCALE` (0.1: model units are world units x 10). An actor's own skeleton is its
  overlay's `<name>_model.inc.c` (static, `s<Name>Skel`) and `<name>_model.h`; an object's is its file and header
  (global, `gMod<Name>Skel`, `OBJECT_MOD_<NAME>_LIMB_...`). A character's set of animations belongs in an object
  (each animation costs about (limbs + 1) x 3 x frames x 2 bytes for the channels that move).
- **The actor** (`src/mod_anim.h`, the overlay kit `src/kit/mod_anim.inc.c`: static functions an actor includes once,
  after its header, so its overlay pays only for what it calls; nothing in the code segment). Its struct keeps a
  `ModSkel` right after its `Actor` (the game's `SkelAnime`, the head's turn, which limb is the head) and its own joint
  and morph tables (`<PFX>_LIMB_MAX` each). `ModSkel_Init` from Init (`SkelAnime_InitFlex` with those tables, its first
  animation looping), `ModSkel_Update` from its update (the animation a frame on; the head turned a little further
  toward Link while he's in front of it, back to the front when he isn't: 45 degrees aside at most, 33 up or down),
  `ModSkel_Draw` from Draw (`SkelAnime_DrawFlexOpa` with a limb callback that adds the head's turn, and never skips a
  limb, which would take the matrices of every limb after it out of step), `ModSkel_DrawEx(skel, actor, play, &pos, yaw,
  scale, postLimb)` for the same at a place, turn and scale of its own with a post-limb callback that notes its limbs'
  points as drawn (the third boss's weak spots, his colossus's body where it fell), `ModAnim_Play(skelAnime, &anim,
  loop, morph)` (looping or once, blended over `morph` frames from the pose it's in; one already playing carries on, a
  once one that has ended starts again) and `ModAnim_Done` (a once one at its last frame). Everything runs from the
  actor's update, so a time stop freezes the animation and the head with it; its draw only draws. What an actor asks for
  before it includes the kit is compiled into it, nothing else (an unused static function still costs its bytes under
  IDO): `MODSKEL_FADE` for `ModSkel_DrawFade` and `_DrawFadeEx` (a skeleton of `fade=True`, drawn on POLY_XLU_DISP by
  `SkelAnime_DrawFlex` at the environment colour's alpha), `MODSKEL_TURNS` for `ModSkel_Turns` (a `ModSkelTurn` table of
  the actor's own, each turn added to its limb's as it's drawn); `ModAnim_At` is a macro.
- **Rigid parts, held poses, fading, shared lists** (stand-psi-stand-skeleton-object, the companion). `Rig.part(name,
  parent, at, parts)` is a limb of parts made about its own pivot (its parent's plus `at`); `Rig.pose(name, pose)` an
  animation of one frame. `Rig(fade=True)` (or `Skin(fade=True)`) makes every material see-through
  (`G_RM_AA_ZB_XLU_SURF2`, its alpha the environment colour's, TEXEL0's times it when textured) and draws each limb's
  parts in their order (no Z written: the order decides what's over what), merging only neighbours of one material.
  A limb whose list loads no other limb's matrix and whose vertices and faces are another's, in its own frame, shares
  that limb's list (its vertices written once). `Model(units=...)` gives a description in units of its own (its
  vertices `scale x units` of its numbers, `<PFX>_SCALE` `1 / units`). The companion's six pose tables became its
  animations, its exponential blends the game's morphs (each the length nearest the old rate: a punch 1 frame, a guard
  3, floating 12), traced frame for frame against the old: its place and its moves' timers the same every frame, its
  limbs the same standing still, within 13 degrees while it changes pose.
- **Refused, naming what:** an animation that moves a bone other than the root, or scales one (the game's limbs only
  turn), with the bone's and the animation's names; morph targets; more than one root bone; a see-through material (a
  skeleton is drawn with the solid faces); a mesh neither bound to the armature nor parented to one of its bones; a
  bound mesh without weights; past 254 limbs (a limb's child and sibling are a u8); an animation the file hasn't got;
  past a JointIndex's 65535 values; an animation's own C name (`Anim(name=...)`) that isn't letters and digits; a file
  with animations and no armature (a skin), rather than imported still with its animations left out; `new-actor
  --object` of a skeleton's object (it has no display lists to draw: `--skeleton` animates it). A limb called None or
  Max (the enum's own `_LIMB_NONE` and `_LIMB_MAX`) is renamed as two limbs of one name are (`_LIMB_MAX_1`). Past 99
  limbs the game's interpolated modes overflow their table of 100 (`SkelAnime_AnimateFrame`): `ModAnim_Play` never
  uses them.
- **Where it starts:** `tools/kit.py new-model <name> --from <file>` of a glTF with an armature writes its description
  with `skeleton=Skin(animations={...})` (each of the file's animations, looping until it says `Anim(loop=False)`);
  `new-model <name> --rig` writes a rig from `tools/templates/rig.py.in` (a stand-in wooden puppet); `new-actor ...
  --skeleton <name>` makes an actor that animates it (a prop or an item action: its first animation looping, its
  second played once every few seconds, its head turned toward Link; a person, an enemy, a boss or a room boss on their
  own templates' blocks), and `new-actor` of any of those kinds without `--skeleton`, `--body` or `--plain` writes a
  rig of its own first (`<name>_body`, at its kind's size: `kit.py`'s `RIG_KINDS`). `tools/kit.py list
  skeletons` shows each with its limbs, head, animations and C names.
- **Checked by** `tools/test_anim.py`: a small model of the game's own code run on the C the kit writes, parsed back
  (the frame data as `SkelAnime_GetFrameData` reads it, the limbs walked and their matrices made as
  `SkelAnime_DrawFlexOpa` makes them, each limb's display list run as the RSP runs it, its matrix and the 0x0D ones
  loaded, its vertices into the buffer at their slots): what it draws matches, triangle by triangle and winding
  included, what glTF's own skinning makes of the trial's flower at every frame of both its animations (within a
  tenth of a world unit), of a file of parts parented to bones, and of one whose channels snap (STEP), bend by cubic
  splines with tangents and turn a long way between two keys, and a rig's limbs as posed; then every refusal. Its
  references are its own, never animkit's: the channels sampled as the glTF spec says, a rig's poses eased from its
  keys, the game's turn multiplied from its three (so a mistake in animkit's sampling fails it). And by the templates
  (an actor of each kind animating a rig, a prop animating an object's skeleton, compiled with GCC and IDO and their
  relocations; the object
  linked on its own at segment 6 and the game's object table holding it), `check_objects.py` (a rig's description has
  no file; an actor's skeleton has its header too), and the trial: its field has a puppet built in Python and a flower
  with an armature (`tools/trial/trial_skeletons.py`, written as Blender's exporter writes one), and the play test's
  step reads their `SkelAnime` (their limbs, their frame moving on, their second animation played once and ended,
  their joint tables against the C, the head before the body, a time stop, and back after leaving).

What it can't do: morph targets (a face changes by a texture or a limb swapped in a callback, as the game's do),
per-limb scale, more than 254 limbs, blended skinning (one matrix a vertex), see-through limbs, and the game's
Player animations' format (Link's are streamed by Player; the mod moves Link only through the kit, `ModBoss_PlayerAct`).

## Ocarina songs of the mod's own

*The rules for adding one (what it's built on, and what it never does) are adding-things.md, "An ocarina song"; this
section is how it works.*

Songs Link learns and plays that the game doesn't have (6.9). The game's 24 are a fixed table
(`sOcarinaSongNotes[24][20]`, `src/audio/code_8019AF00.c`) sized into the quest page, the staff's demonstration, a
24-bit mask of the ones that can be played and the `QUEST_SONG_*` bits, so the table can't grow: the mod's songs are
heard beside it, never in it. Each is a line of `src/mod_songs.def` (`src/mod_song.h`, `src/code/z_mod_song.c`), append
only: its name (`MOD_SONG_*`), its title, its notes (a string of the buttons: `A` `v` `>` `<` `^` for A, C-Down,
C-Right, C-Left, C-Up, 5 to 8 of them), what it's played on (`MODSONG_OCARINA`, Link's own, or an
`OCARINA_INSTRUMENT_*`: "On another instrument" below), its learned flag (a `keep` place flag, or `MODSONG_KNOWN`), its
fight rule and ability flags, and what it does: `MODSONG_NOTE` (nothing more), `MODSONG_WARP` (an entrance) or
`MODSONG_MODULE` (its module's `onSong`). Its id is `MOD_SONG_FIRST` (0x40) plus its line's place, past every song of
the game's. Its first line is the truck's horn's (`MOD_SONG_FIRST_HORN`, on the Deku trumpet).

- **Heard.** Free play's notes go to the audio code's own buffer of the last eight
  (`sCurOcarinaSongWithoutMusicStaff`, `sOcarinaWithoutMusicStaffPos`: the pitches the game checks its own songs
  against at each new note, `AudioOcarina_CheckSongsWithoutMusicStaff`), and the game looks for a song in
  `Message_DrawMain`'s `MSGMODE_OCARINA_PLAYING` (`z_message.c`), as it draws: in stopped time too. The patch's one
  line there asks the lifecycle dispatcher first (`ModHooks_Ocarina`, the `onOcarina` point: the `song` row's
  `ModSong_OnOcarina`), which reads the same buffer: when its last notes are a learned song's, free play ends the way
  the game ends it for a song it hands to the scene (the Termina Field wall's, Evan's): the ocarina stops reading the
  pad and checking for songs (`sIsOcarinaInputEnabled`, `sOcarinaFlags`, cleared as the game's own check clears them
  when it hears one, so no press after it sounds), `NA_SE_SY_CORRECT_CHIME`, the last note ringing on until the box has
  gone (the row's `frameInput` then turns the ocarina's sound off: never the game's 20-frame
  `AudioOcarina_SetOcarinaDisableTimer`, which would still be counting if another staff opened), the box closed,
  `lastPlayedSong` the song's id and `ocarinaMode` `OCARINA_MODE_EVENT`, with `ocarinaAction` `OCARINA_ACTION_FREE_PLAY_DONE` so that, as
  for the game's songs, the message system hands the ocarina back (`OCARINA_MODE_END`) once the box has gone, two
  frames later. The game's own look is skipped that frame. Only plain free play (`OCARINA_ACTION_FREE_PLAY`) is listened
  to: on Link's ocarina, with the game's songs on, for the ocarina's lines; in another instrument's free play (below),
  for that instrument's. A song of the game's heard on the same note is the game's. Two songs of the game's are written as it runs, so `tools/check_songs.py` can't know them: the scarecrow's
  (any eight notes Link chose, checked in free play once he's taught it) and, near it, the Termina Field wall's (eight
  random notes or one of Ocarina of Time's). A learned song heard inside one of them that a further note could still
  finish (the buffer's last notes, its own among them, that song's first) is held while Link plays on: if he finishes
  it, it's the game's; if he plays another note, neither; if he stops, the mod's is taken about a second (20 frames)
  later. A note bent with the stick, or raised or lowered with R
  or Z, isn't its button's, for the mod's songs as for the game's.
- **On another instrument.** A line whose instrument is an `OCARINA_INSTRUMENT_*` (a horn's, an organ's) is heard
  only in that instrument's free play, which an actor of the mod's opens: `ModSong_OpenFreePlay(play, instrument,
  owner)` (false while a text box is up) puts the staff up in free play with none of the game's songs on (so none
  warps or changes time, and the game's buffer of pitches starts afresh), and the listener holds the instrument's sound
  for the staff's whole length (the message system gives Link's own as the staff starts and after a wrong note) and
  looks only at that instrument's lines; the ocarina's lines and the game's songs aren't heard there, nor its lines on
  Link's ocarina. `ModSong_FreePlayOpen(play, owner)` says whether the owner's staff is still up (put away with B, or
  a line heard), `ModSong_FreePlayNotes(owner)` how many notes it's had (a honk a note). Heard, it's handed over as
  every song is (`lastPlayedSong`, `OCARINA_MODE_EVENT`, the kit's note), but the staff is put away as B puts it away:
  no chime, the instrument's sound off at once (the horn as it always was). A teaching melody plays on the line's
  instrument. The truck's horn is the first (`ovl_En_Truck`, R at the wheel: the first boss's tune).
- **Listened for.** Whoever listens takes it as a game's song: the boss kit's take-once note (`ModNote_Song`,
  `ModBoss_TakeSong`) keeps the mod's songs in a word of their own (`MOD_SONG_FIRST` to `+ 31`), so an event or a boss
  frozen while Link played takes it later; a boss's `MODBOSS_ENC_SONG` line and a trigger's `MOD_TRIGGER_SONG` name a
  `MOD_SONG_*` as they name an `OCARINA_SONG_*`.
- **What it does** waits until Link is free of the ocarina (no text, no cutscene, alive, no scene change:
  `ModLink_CanAct`) and time moves (the row's `frameWorld`): a warp is the game's warp fade, out to white and in from
  it (`TRANS_TYPE_FADE_WHITE`, a blue warp's), to its entrance, with the blue warp's own sound as it begins
  (`NA_SE_EV_LINK_WARP`, `Door_Warp1`'s, played once: it doesn't loop), Link arriving as its spawn's start mode has him
  (a scene of the mod's: `PLAYER_START_MODE_B`, standing); a module song calls its module's `onSong(play)` once. What
  a song heard in a scene would have done goes with the scene.
- **Refused.** Each line is a line of the ability registry (`MOD_ABILITY_SONG`, its id the song's: `z_mod_ability.c`
  includes `mod_songs.def`), asked as the song is heard (`ModBoss_Allows`): songs work in boss fights (the user's
  decision) unless a line or a boss's own rules (`ModBossRules_Set(rules, MOD_ABILITY_SONG, MOD_SONG_X, ...)`) refuse
  it. A warp also goes only where the Song of Soaring would (`interfaceCtx.restrictions.songOfSoaring`: the scene's
  own, a minigame's run, and a fight's `MODBOSSFIGHT_NO_SONGS`), and only into a scene whose pieces are all in this
  ROM (`ModForeign_SceneAbsent` of its entrance's scene: a scene of another game's, "Pieces of other games: the
  fill"), both asked by one static test, `ModSong_WarpRefused`. Refused, at the note, it's the game's own wrong note:
  the ocarina off, `NA_SE_SY_OCARINA_ERROR`, and free play starts again (`MSGMODE_OCARINA_STARTING`, as for a song not
  learned): never a chime and then nothing, as a warp `ModScene_Go` refuses would be (its own refusal of an absent
  scene stays, a second guard).
- **Taught.** The game's staff demonstrations are fixed to its 24 songs, so a teacher shows the notes as text: a
  message with the buttons' glyphs (`[A]` `[C-Up]`..., `MOD_SONG_TEXT_<NAME>`, which `tools/kit.py new-song` writes),
  while `ModSong_Teach(play, song)` plays the melody and sets the learned flag. The melody is the game's own ocarina
  playback (what the "you played" box and the game's teachers use: `AudioOcarina_SetPlaybackSong`), its song pointer
  (`sPlaybackSong`) set to the line's notes written as the game's songs are (a beat each, the last held, a short rest
  between two the same), on the ocarina's instrument: no sequence, no patch line and no ROM for it. It plays while
  Link talks or a text box is up, and the row's `frameInput` ends it with them (before Player reads his input, so it
  never plays over his own ocarina) or when it has played out, turning the ocarina's sound off and the music back up.
  Whether it has played out is the playback's staff, the audio's copy of its state written at the start of each frame:
  `ModSong_Teach` writes it as playing at once (as `EnGakufu` writes the staff), so a teacher of any category, one
  that updates before Player (a solid piece's `ACTORCAT_BG`) or a dispatcher row above `song`, is heard.
  `new-song --teacher` makes a person who teaches it (`tools/templates/song_teacher.c.in`: its text the song's, the
  melody and the flag as the talk begins, `Actor_TalkOfferAccepted`).
- **Checked** (`tools/check_songs.py`, check.sh): a line's instrument is `MODSONG_OCARINA` or one of the game's
  (`include/z64ocarina.h`, but `OFF`); its notes are never a song of the game's, one inside it or it inside one, nor
  another line's of the same instrument either way (the game checks every learned song at each note, and so does the
  mod: the shorter would always be heard first; a line on another instrument is kept off the game's songs too, a tune
  the player knows meaning one thing), read from the game's own table of the buttons free play checks
  (`gOcarinaSongButtons`: decomp source, all but the scarecrow's and the Termina Field wall's, written as the game
  runs) and the nine songs of Ocarina of Time's the wall may show (`sOoTOcarinaSongNotes`); its flag is a `keep` place
  flag; a warp's entrance a spawn its scene has, never a scene of the mod's whose way out is the way back (the respawn
  data only a door marking it writes, which a song's warp doesn't: `tools/check_scenes.py`'s rule for every way in);
  a module song's function its module's, included by `z_mod_song.c`. A title is any of the font's characters, commas
  and parentheses too. `tools/check_abilities.py` reads its fight rule as the registry's line. One clash is let
  through: a line may be one of the wall's nine songs of Ocarina of Time's (the same notes, never one inside the other)
  as that song itself, titled as `check_songs.OOT_WALL_TITLES` names it ("Prelude of Light"...) and played on
  `MODSONG_OCARINA`. The same tune means the same thing: at the wall, while it shows that song, the game's own check
  comes first on the note and the wall answers as in the game; anywhere else the wall's songs aren't listened for, and
  the line is heard. A wall song the table has no title for fails the check (a comment renamed in the decomp).
- **Untaught songs.** A learned line with no teaching text (no `MOD_SONG_TEXT_<NAME>` in `src/mod_song.h`: `new-song
  --untaught`) is a song Link knows from his own story: the actor whose story gives it learns it with `ModSong_Recall`,
  never `ModSong_Teach` or a talk's `MODTALK_TEACH` line, which `tools/check_songs.py` refuses for it. Its notes are
  never told: no message of the mod's (`assets/text/mod_message_data.h`: its glyphs, a code like `BTN_CUP`, or the
  buttons' names) and no line of `README.md` (the buttons' names, glyphs, arrows or a line's letters) spells them in
  order with only separators between (spaces, punctuation, arrows, "then", a colour), and the quest page shows only the
  game's own songs. The player works them out by ear (a story may hum it, `ModSong_Hum`); developer files may name
  them (the line's comment, docs, `kit.py list ocarina`). `tools/test_songs.py` tries each refusal on stand-ins.

A time stop wins: a song is heard in stopped time, as the game's are (the message system runs then), and
handed over at once, the note keeping it for a frozen listener; what it does waits for time to move.

**Game songs taken in one place.** A song of the game's played in a place of the mod's choosing does the mod's thing
there instead: a line of `src/mod_game_songs.def` (`MOD_GAME_SONG(name, song, scene, does, to, module, when, text)`,
`tools/kit.py new-game-song`). The message system's one line in `MSGMODE_18` asks the dispatcher's `onGameSong` point
before the game acts on a song (`ModHooks_GameSong`); the songs' row (`ModSong_OnGameSong`) finds the first line of
that song whose scene and `when` hold and takes it: a `note` handed to the listeners (`ModNote_Hear(OCARINA_SONG_*)`), a
`warp` to its entrance with the game's warp fade, a `module`'s `onSong`, each once Link's free and time moves, or a
`refuse` in the game's restricted-song box (the line's text, or the game's own). A song the scene's restriction already
refuses stays the game's refusal (and a warp where Soaring is refused or into a scene whose pieces aren't in the ROM:
`ModSong_WarpRefused`, the song the game's own again), and its fight rule is its ability line's
(`MOD_ABILITY_GAME_SONG`). The trial's two lines refuse the Song of Time in the Trial Hall and make it a warp to
South Clock Town in the Trial Field (a warp never leads into a scene of the mod's: its way out is the way back). The
mod's own line, `MOD_GAME_SONG_ADULT_SOARING`, refuses the Song of Soaring anywhere while `ModBody_IsAdult` holds:
Termina is gone for adult Link, so Tatl's two boxes (`--tatl`: her box type, shown in the restricted-song box's place)
come up where the owl's map would, the clock and the scene untouched, and the Song of Time is his only way back. For the
child the line doesn't hold, and Soaring is the game's. `MOD_GAME_SONG_MARIO_ELEGY` refuses the Elegy of Emptiness
anywhere while `ModBody_IsMario` holds: its shell would be Link's, so Tatl's box comes up where the shell would.

Not possible: the pause screen's quest page and the game's staff demonstration for the mod's songs (they're the game's
24), and the Song of Soaring's owl points. Code: `z_mod_song.c` and its row's `onOcarina` entry are in the code
segment (its handling of a song held inside the scarecrow's or the wall's, the pad and the sound off, the teaching
staff among it); the first line costs the most (the listener live, its ability line and text), each after it little.

## Timers, minigames and the quest log

*The rules for adding one (what it's built on, and what it never does) are adding-things.md, "A timer on the HUD", "A
minigame" and "A quest, and the journal"; this section is how it works.*

A timer on the HUD, minigames (their rules, score, end, reward and best score) and a log of quests, the mod's own
Bombers' Notebook (6.10). Each is a kit piece nothing of the mod's uses yet: the lists ship empty and nothing starts a
timer, so the game is as it was. The trial build plays all three (below).

- **The HUD's timer** (`src/mod_timer.h`, `src/code/z_mod_timer.c`, row `timer`; what an owner calls, `ModTimer_Start`
  to `_Add`, the timer kit's, the overlay kit `src/kit/mod_timer.inc.c` its C file includes). The game's timers (`TIMER_ID_*`,
  `include/z64save.h`) are drawn and counted by the interface (`Interface_DrawTimers`, `z_parameter.c`): the clock and
  its digits under the hearts, coming from the screen's middle to their place as one starts, red and beeping in their
  last ten seconds. `ModTimer_Start(owner, seconds, countUp)` lends one of them, the game's second minigame timer
  (`TIMER_ID_MINIGAME_2`), to one owner at a time (an actor, or a static of a module), counting down from `seconds` or
  up to them (0: up to the most it shows), at most `MODTIMER_SECONDS_MAX`, 5:59.99: the HUD's first digit counts whole
  6-minute blocks, not tens of minutes (`Interface_GetTimerDigits`; the game's own timers never start above 5 minutes),
  so from 6:00 on it would show the wrong time; it's refused while another owner has it, or while one of the game's own minigames is running
  it. `ModTimer_Left` and `_Elapsed` (hundredths, as the HUD last showed them) and `_Done` (ran out; a count-up is held
  at its end) answer only the owner, and `ModTimer_Stop` turns it off. The game counts its timers in real time
  (`osGetTime`), not in frames, so on their own they ran on in a time stop: the row's `frameInput`, which runs in
  stopped time, holds the owned timer still while time is stopped, in the game's own stopped state (`TIMER_STATE_7`,
  which still draws it at the time it last showed), and gives the stopped time back after (`timerPausedOsTimes`), so
  it counts on from where it stood. The game holds its timers itself while it's paused, in a game over, a text box, a
  cutscene or a scene change, and takes that time off as it lets them go: the row stops or restarts the timer only
  while the game isn't holding it (its own test, replicated), so no time is taken off twice. The timer ends at a scene
  change (`onSceneStart`: the game's timers outlive a scene, the owner doesn't) and at a game over (`onDied`). The game
  draws and counts only the first timer that's on, and the postman's, the first minigame's and the moon crash's come
  before it: while one of those runs (the clock tower's roof on the last night), the mod's waits.
- **The cycle's clock** (`ModClock_CycleMinutes()`, `src/mod_timer.h`): minutes since 6:00 of the first day, the
  game's day and time of day as one number that never wraps at midnight (`MODCLOCK_DAY_MINUTES` a day; the fourth
  day's dawn counts too). What lasts a day or more counts with it: the march's march, a squash's day ("Squashed
  flat"). While a scene change is on, the game's clock may stand at the new dawn's before the day has turned, so a
  caller that writes a time down waits for the change to end (the squash asks `MOD_LINK_NO_TRANSITION`).
- **Numbers on the HUD** (`ModHud_Number(play, value, digits, x, y, r, g, b, a)`, `src/mod_hud.h`): a number in the
  game's own counter digits (`gCounterDigit0Tex`, the interface's `parameter_static` at segment 2 while it draws), each
  with its shadow, asked for every frame it shows (from Draw or a `drawHud` row, never Update, like a hint) and drawn
  with the hints. A minigame's score is one. An icon of the interface's own beside it (`ModHud_Icon(play, icon, x, y,
  a)`: `MODHUD_ICON_SMALL_KEY`, the small key counter's, in the game's own colours for it) is asked for the same way and
  drawn just before the numbers: a counter the game shows only in its own scenes (the small keys', only in its
  temples) is an icon and a number in a scene of the mod's.
- **Minigames** (`src/mod_game.h`, `src/mod_games.def`; the code an overlay kit, `src/kit/mod_game.inc.c`). A minigame
  is an actor of the mod's running a `ModGame`, a struct it fills in Init: its line (`MOD_GAME_*`), its timer's
  `seconds` (with `MODGAME_COUNT_UP`, a count-up), what it refuses (`refuse`, ability registry flags: a line with any of
  them is refused; and `rules`, lines of its own by `ModBossRules_Set`, the fight rules' type), `MODGAME_NO_SONGS` (the
  Song of Time, Double Time, Inverted Time and Soaring refused with the game's own text, the scene's song restrictions,
  as a boss fight's `NO_SONGS` does), `MODGAME_AREA` with `area` (a `ModTrigger`: Link must stay in it), its rewards
  (`ModGameReward`s by score, best first: a get-item held up, a mod item or rupees, each given every time or `once` by
  a `ModFlag`) and `MODGAME_SHOW_SCORE`. `ModGame_Begin` starts it (refused during a boss fight, while another minigame
  is on, or while the HUD's timer isn't free), `ModGame_Update` every frame ends it when its timer runs out, when Link
  leaves its area and when a boss fight begins, `ModGame_End(..., MODGAME_GOAL)` is its own end (and `MODGAME_QUIT`
  from Destroy), `ModGame_Reward` gives the reward its score reached, `ModGame_Draw` puts its score under the timer. At
  its goal or its time's end its score counts: the best kept in the save if it's better (`modSave.gameBest`, its line's
  slot; a line says whether more or less is better, or keeps none), and its reward chosen; leaving its area or quitting
  forfeits both. Its code is static functions the actor includes (`#include "kit/mod_game.inc.c"`), so it's in that
  overlay and in RAM only while it lives; what the whole game needs is the code segment's: the timer, the score's
  digits, and its rules, which are asked as a boss fight's are (see [The boss fight's rules](#the-boss-fights-rules)).
  `tools/kit.py new-actor En_<Name> --kind minigame [--quest NAME]` starts one (`tools/templates/minigame.c.in`): a
  person who starts a run to a mark against a 30-second timer when Link talks to him, as his box closes (with ModTalk,
  6.3, a line of a conversation hands the actor the step instead), the time left his score on the HUD (in tenths),
  vehicles and the warp songs refused while it's on, a reward by score (rupees), the best kept, and his quest begun and
  finished. It writes his line in `src/mod_games.def` (append only: a line's place is its slot in the save, four of
  them, the last kept for the trial build's) and his three texts.
- **The quest log** (`src/mod_quest.h`, `src/code/z_mod_quest.c`, `src/mod_quests.def`, row `quest`). A quest is a line,
  `MOD_QUEST(quest, keep, text, steps)` (append only: its place is its nibble of the save, sixteen of them, the last
  kept for the trial build's), its steps
  a message each in a row of ids from `text`. Where it is, is its nibble of `modSave.questSteps`: 0 not begun, 1 to its
  `steps` under way at that step, 15 (`MODQUEST_DONE`) done. `ModQuest_Advance(play, quest, step)` moves it on (only
  forward: asking again changes nothing, so a caller can ask every frame) with the game's notebook jingle
  (`NA_SE_SY_SCHEDULE_WRITE`) and a notice on the HUD, "QUEST LOG UPDATED" for two and a half seconds through the
  hints' stack, in the screen's middle (y 104): the hints are drawn before the game's buttons and magic meter, which
  would cover it in the top band, and above it is where a minigame's timer comes on. The notice is a ROM file of its own (`mod_quest_static`: `tools/gen_quest_textures.py` writes its
  texture), read into the actors' heap as it starts and let go once it's gone (a frame after its last draw, which the
  RDP may still be reading), so it costs no RAM the rest of the time; with no room for it there, the jingle alone. A
  `MODQUEST_CYCLE` quest is begun again by the Song of Time and a moon crash (the row's `onCycleReset`), a `KEEP` one
  stays. A table asks and moves a quest as a flag: a `ModFlag` of kind `MOD_FLAG_QUEST` (`src/mod_boss_spawn.h`), its
  id `MOD_QUEST_FLAG(quest, step)` (the quest in its high bits, the step in its low nibble), is on while the quest is
  at that step or further on (`ModFlag_Get`: `ModQuest_Step(quest) >= step`, so `MODQUEST_DONE` only once it's done)
  and set by moving it on (`ModFlag_Set`: `ModQuest_Advance`, only forward; cleared, nothing); so a place line's
  condition, a talk's IF and its FLAG read and write the quest itself, never a flag of their own that copies it
  (`tools/check_quests.py` checks every `MOD_QUEST_FLAG` names a quest and a step it has). The journal is the mod's
  own pouch item, `ITEM_MOD_JOURNAL` (its line in `src/mod_items.def`, its use `ModQuest_UseJournal`, its icon
  `tools/item_journal.py`'s stand-in; the sword master gives it as his quest begins), calling
  `ModQuest_ShowJournal`: each quest under way, its step's message, a box each in the log's order (A at a box's end
  goes on to the next before the game's own text update would close it; B closes it, and A on the last), or one box
  saying there's none (`MOD_QUEST_TEXT_NONE`). While it's open Link stands still: the row takes every button and the
  stick from Player (`MODINPUT_OWNER_JOURNAL`, a take). The game's own Bombers' Notebook is its people's, photos' and
  pages' fixed tables, and isn't reused. `tools/kit.py new-quest NAME --steps "..." [--title "..."] [--cycle]` writes
  a quest's line and its messages (its title in red over each step); `kit.py list quests` and `list games` show the
  lists with their slots.
- **Checked by** `tools/check_quests.py` (check.sh, and on the trial's copy with `--trial`): no more lines than the
  save keeps, less the last of each on the mod's own (the trial build adds its quest and minigame to the mod's lines,
  so a mod with all of them taken would fail check.sh and the CI trial build: `kit.py new-quest` and `new-actor --kind
  minigame` stop one short, and only the trial's `--trial-slot` takes the last); a quest's name none of
  `mod_quest.h`'s own (`NONE`, `MAX`, `COUNT`, `TEXT_...`, which would break its enum: `new-quest` refuses them too); a
  quest's steps 1 to 14 and each step's message a real one with a define; the minigame template compiled with the
  others; and the trial build.
- **The trial build** (`tools/kit.py trial`) makes a quest (`MOD_QUEST_TRIAL_RUN`, kept, one step) and a minigame
  (`En_Trial_Runner`, `--quest TRIAL_RUN`) with those commands, and the Trial Field's description places the runner on
  the grass west of the way in, facing north; his mark is 700 ahead, past the ember strip. The play test's trial route
  plays it ("minigame and quest", after the Trial Field): the runner found by his actor id (his line in the trial's
  patch), talked to, the HUD's timer on as his box closes and his quest begun, a time stop raised by the companion's own
  timer once the timer counts (the timer must stand still on the HUD, then count again after it), the run to his mark,
  the quest done and the best score kept, both read from the save.

## The save: the flag registry and the mod's save area

*The rules for adding one (what it's built on, and what it never does) are adding-things.md, "Saved state"; this section
is how it works.*

Everything the mod keeps in the save is in one of two places (the place flags, a puzzle's or an event's, are bits of
the second, named by the first: see [Puzzles and events](#puzzles-and-events-the-kits-general-names)).

**Week event flags, through the save-flag registry.** `tools/mod_flags.py` lists every bit the mod uses in the
week event bytes (93 to 99, in bits the game never uses): one row each, with its byte and bits, how long it lasts, the
module that owns it and what it is. It writes `src/mod_flags.h`, which the modules' headers include: the
`WEEKEVENTREG_MOD_*` flags (`CHECK_`/`SET_`/`CLEAR_WEEKEVENTREG`), the `MOD_*_BYTE` bytes with their bit masks, and the
free bits that are left (`tools/kit.py list flags` lists them). How long a row lasts:

| Lifetime | Meaning | Rows today |
| --- | --- | --- |
| `keep` | In the save and through the Song of Time | the fire power's power and its tree, the pouch's items, telekinesis's level, a story file |
| `cycle` | In the save; the Song of Time clears it | The salesman's lines about the gathering this cycle, the march |
| `keep+crash` | Kept, and put back after a moon crash reloads the file from its last save | The prologue and Tatl's lines seen |
| `retired` | An old place of a flag that moved, read only by its migration, its `to` the row it moved to | 99_80, telekinesis's first pouch flag (`ModItem_OnSaveRead`); 94_08 and 94_80, Tatl's puddle warning and the gathering's fall, place flags since version 2, and 99_01, owning the katana, its bit of `modSave.bladeOwned` since version 3 (`ModSave_OnSaveRead`) |

The lifetimes are generated, not written by hand: `mod_flags.h` has `MOD_FLAGS_PERSISTENT_93` to `_99`, which
`z_sram_NES.c` ORs into its `sPersistentCycleWeekEventRegs` rows (the Song of Time clears every bit not in them), and
`MOD_FLAGS_CRASH_KEEP`, which `z_mod_flags.c` copies out before a moon crash's reload and puts back after (its row in
the lifecycle dispatcher). A new flag is one row and a re-run of the script; the patch doesn't change.

The place flags are rows too (`PLACES`: `place(name, bit, lifetime, owner, what)`, `keep` from bit 0 or `cycle` from
bit 64), written into `mod_flags.h` as `MOD_PLACE_FLAG_*` with the free ones.

`scripts/check.sh` runs `tools/mod_flags.py --check`, which fails when two rows share a bit; when the mod (`src/`,
and the lines the patch adds) names a week event bit or byte by number that isn't one of the game's own flags, or a
`WEEKEVENTREG_MOD_*` name with no row; and when the game's own files, as committed (`git grep` on the decomp's `HEAD`,
without the patch: `.c`, `.h` and `.schl`, not `flg_set.c`, the debug flag editor that lists every byte), name a bit
of a row, by any of `z64save.h`'s flag names, by number or by byte (`WEEKEVENTREG(n)`, `weekEventReg[n]`). Only a
`retired` row may be read by the game: 99_80 moved because the Romani Ranch bedroom door's schedule
(`scheduleScripts.schl`) reads it. A `retired` row names where it moved to (`to`: a flag's or a place flag's row, or a
field of the save area, `modSave.<field>`), and
only a migration (`z_mod_save.c` or `z_mod_item.c`) reads it; it stays a row, so its bit is never handed out again
(an older file has it set until its migration runs). It also checks that the game's own bits in bytes 93 to 99 are exactly the
registry's `GAME_USES`, which the free list relies on. An index the code computes (`weekEventReg[i]`) can't be
checked. For the place flags, it fails on a `MOD_PLACE_FLAG_*` name with no row, a `MOD_FLAG_SAVED` (or
`MODBOSS_FLAG_SAVED`) flag whose id isn't a row's name, `placeFlags` named in code outside the boss kit's flags
(`z_mod_boss_spawn.c`) and `mod_save.h`, and a `mod_save.h` whose `placeFlags` or cycle split isn't the registry's.

**The mod's save area: `SaveInfo.modSave`** (`src/mod_save.h`). SaveInfo's `unk_DF4`, 0x54 bytes the game never reads or
writes, is renamed `modSave` through the patch (`z64save.h` includes `mod_save.h` for its struct, so new fields don't
change the patch). It's written and read with the rest of the file by both a normal save and an owl save, and every file
has zeros there (`Sram_ResetSave` zeroes SaveInfo for every new file, and nothing wrote it since); `z_mod_flags.c`
asserts at compile time that it is still at 0xDF4 and 0x54 long, so nothing after it moved. With only a few free week
event bits left, **new saved state goes here**: a field takes bytes from the end of `unused`, zero means "not yet", and
the Song of Time doesn't clear it (a `cycle` field is cleared by its module's `onCycleReset`). `version` is for
migrations: the version of what the mod keeps in the file that the file has been brought up to (`MOD_SAVE_VERSION`, 3
today). A change of it raises `MOD_SAVE_VERSION` and adds a step to `ModSave_OnSaveRead` (`src/code/z_mod_save.c`, the
dispatcher's first `onSaveRead` row), which runs every step past the file's version, in order, as the file is read in,
then sets its version (a file from a later version keeps its own). A file not saved since is read in again from the same
place and goes through the same steps, so each must give the same file every time. `tools/test_save_migration.py`
(check.sh) runs the steps on the host over every item id, version 2's over every mix of its bits and version 3's over
the katana's old bit, the blade chosen and every mix of the Great Fairy's Sword on the twelve C buttons, and the play
test's `saves:` steps play the lifetimes, the moon crash and old files' owl saves in the game (see [The play
test](#the-play-test)). Version 1 gave the mod's items ids of their own (see [Fresh item
ids](#fresh-item-ids-and-old-saves)). Version 2 made two events' week event bits place flags (Tatl's puddle warning,
`MOD_PLACE_FLAG_PSI_INTRO_SEEN`, and the gathering's fall, `MOD_PLACE_FLAG_GATHER_FELL`: each old bit a `retired` row,
its `to` the place flag, moved by the step's `sMovedToPlaces`), and put telekinesis in the pouch of a file with its
level and no pouch flag (a file from before it was an item). Version 3 gave the blade registry its fields (`blade`,
`bladeOwned`, `bladeFlat`, `bladeFlatSword`: see [The blade registry, and the blade
slot](#the-blade-registry-and-the-blade-slot)): owning the katana, a week event bit before (99_01, a `retired` row
naming `modSave.bladeOwned`), became its bit there, the katana chosen if his own sword was (a file that had it always
held it), and every C button holding the Great Fairy's Sword is emptied (a B blade now, chosen in its slot). The other
flags stay where the registry puts them.

The area's last 16 bytes are the quest log's and the minigames' (6.10: taken from the end of `unused`, so a field taken
from its start never moves them): `questSteps[8]`, a nibble for each of sixteen quests (`src/mod_quests.def`'s order;
0 not begun, 15 done), and `gameBest[4]`, a best score for each of four minigames (`src/mod_games.def`'s order; 0 none
yet). Every file has zeros there, the game's own included (nothing ever wrote past `placeFlags`), and zero is their
"not yet": no migration. The Song of Time clears a cycle quest's nibble (the quest log's `onCycleReset`); a best score
stays. The charm's on (`charmOn`, the byte after the blades') is
the first field taken from the start of `unused`: 0, off, in every older file, kept through the Song of Time.

## The item registry

**The rules.** A mod item is given with `ModItem_Give(play, item)`, taken back with `ModItem_Take`, turned into
another with `ModItem_Replace` and asked about with `ModItem_Owned`, never through its pouch flag or `ModPouch_*` in
new code; an item whose owner claims every button while it's on reads its own C button with `ModItem_PressedOwn`; a
cutscene that hands one over gives it before Link is let go. The rules of its line (its id the mod's own,
`MOD_ITEM_ID_FIRST` plus its line's place, never one of the game's, an `ITEM_MOD_*` define elsewhere, a branch for one
item in a vanilla file or an edit of `gPlayerFormItemRestrictions`; the game reaching it through `ModItem_*` and
asking the registry first wherever it reads a table by an id that can be a mod item's, `tools/check_item_ids.py`; a
game person's words to it a line of `src/mod_reactions.def`, said through the item registry's `onTalk` row,
`ModItem_OnTalk`, and a voice: [A game person's talk](#a-game-persons-talk)) have their home in its checklist:
adding-things.md, "A pouch item". A reaction's `how` is `MODSAY_ENDS` (its box, then the talk ends) or
`MODSAY_THEN_THEIRS` (its box, then the person's own talk), with `| MODREACTION_WORN` for one said only while the item
is on; its person is the game's actor or the remake a REPLACE line stands in its place (`ModPlace_Is`); its flag a
save-flag row, set once its box has been read.

Every item of the mod's (the pouch's) is one line of `src/mod_items.def`, an X-macro list that each file needing a
column expands (`#define MOD_ITEM(...)`, then `#include "mod_items.def"`). Append only: a line's place is the item's
pouch slot and its id, which the save keeps on the C buttons it's equipped to. A line gives:

- **the id** (`ITEM_MOD_*`, an enum in `src/mod_item.h` built from the lines: the one place an id is given), the
  mod's own, `MOD_ITEM_ID_FIRST` (0xD0) plus the line's place (see [Fresh item ids](#fresh-item-ids-and-old-saves)),
  and **the pouch flag** (its line's `owned`, kept in `sItems` with the rest of the line);
- **its ability line** (the fight rule and what it can do), which `z_mod_ability.c` takes from the list in place of
  a line of its own (`tools/check_abilities.py` reads the list too);
- **its icon and name** (texture names from `src/code/mod_item_textures.inc.c`, in the ROM file `mod_item_static`):
  `ModItem_LoadIcon` (the C buttons, `Interface_LoadItemIconImpl`) and `ModItem_LoadName`
  (`Kaleido_LoadItemNameStatic`) read it from the ROM into the game's own buffer, with `DmaMgr_RequestSync` where the
  game would read its archive with `CmpDma_LoadFile` (the same buffers, the same sizes; the game's archives are
  compressed a file at a time, the mod's file isn't compressed at all); `ModItem_Icon` gives a texture to draw from
  (the pouch's quad and the equip animation in the pause menu, and a shop's counter, 6.4; any other item's is its
  `gItemIcons` entry): one of up to `MOD_ITEM_ICONS` icons the registry keeps in RAM, each a block of 4 KB of the
  actors' heap only while it's drawn (so as many as are in view at once, whatever the number of items), read in from
  the ROM when the item isn't in any. An icon with stages (the Hollow Key's, filling in piece by piece) is
  a line of the registry's `sIconStages`: its line's icon is every stage one after another (texkit's
  `emit_icon_stages`), its function says which is shown, both readers take that one, `ModItem_Icon` keeps it by
  `MOD_ITEM_ICON_STAGE_KEY(item, stage)`, and `ModItem_IconChanged` has the C buttons it's on load it again when
  its stage moves on. An item whose icon and name are data read from elsewhere as they're shown (a data-driven item's: the
  Zelda maker's runtime reads its items' from a project's pool, maker/README.md, "Items") is a row of the registry's
  `sLooks`: its function (`ModItemLookLoad`, `src/mod_item.h`) reads the icon or the name asked for into the buffer
  `ModItem_LoadIcon`, `_LoadName` or `ModItem_Icon` would read the line's own into (writing back from the data cache
  whatever it writes with the CPU), or answers false to have the line's own read, its stand-in; the line keeps
  everything else. It's given the frame (`ModItem_Icon(gfxCtx, item)`: the graphics
  context's count of frames, which only goes up) and keeps the frame each icon was last drawn from: a new one goes only
  in one neither this frame nor the frame before drew from, which the RDP may still be drawing while this frame is
  built (the frame before that is done: the game waits for each frame's graphics task before it sends the next), or in
  a new block when none is free. With none free and no block to be had (all `MOD_ITEM_ICONS` drawn from, or no room)
  it's refused (NULL), and the caller draws no icon that frame: so whoever asks, and however many, an icon is never
  read in over one a frame in flight draws. Both places in the pause menu draw the item the pouch shows
  (the equipping starts from it, and the pouch's cursor isn't updated while it runs), so it's read once when the pouch
  turns to it, and then drawn from RAM, while the world (and any counter) isn't drawn; the pouch's quad goes without
  only in the menu's first frame, when every block was drawn from the frame before and the heap has no room for
  another. Outside it, whatever is in view draws its own (a counter's items, a data-driven item's pickups, a give's
  hold-up), up to `MOD_ITEM_ICONS` in all; one past them is left off while they're drawn. The icons' blocks
  (`gModItemIcons[i]`) aren't the code segment's: each is taken from the actors' heap when an icon needs one and no
  block drawn from two frames ago is there to reuse, from its top end (`ZeldaArena_MallocR`, so an overlay a give or a
  shop loads while one is held lies below it), and given back by the registry's row (`frameInput`, in stopped time
  too) two frames after the last draw from it, forgotten at a scene's start: one icon in view costs 4 KB, three 12 KB.
  In the pause menu (its overlay in the kaleido area, Player's out: nothing else can load) one is taken whenever it
  fits; anywhere else (a give, a shop's counter, a pickup) only if the heap still keeps the margin beside it
  (`ModObjStream_MarginKept`, the margin's one home), and refused that frame (NULL) otherwise. The patch's equip
  animation draws nothing the frame it's refused. The play test reads it (`mm.Game.item_icon_space`) after the pouch's
  step and at the route's tightest moment, paused there (`pause_icons`);
- **its press**: `use`, the item's handler (`s32 use(play, player, btn)`, true when used); `press`, how Player takes
  it (`MOD_ITEM_EMPTIES_HANDS`: when used, he puts away what he holds, for the shard's and the fire power's cutscenes;
  `MOD_ITEM_KEEPS_HANDS`; `MOD_ITEM_ASKS_LATER`: the press only asks, and the item tests its needs when it acts, as
  telekinesis does in its `frameInput`); `here`, where it works (NULL: anywhere); `start` and `stop`, what it needs
  of Link (`ModLink_CanAct`) while it's off and while it's on (`isOn`), separately, because turning something off
  mustn't be refused the way turning it on is (every stop is 0 today);
- **its forms**, the forms its C button works in;
- **`given`**: what having it means besides its flag, run by `ModItem_Give` whoever gives it (NULL for most). The
  fire power's takes a reborn fruit off its tree (one at a time); telekinesis's (`ModPsi_Given`) gives it its first
  level, so a telekinesis given by a chest works as the puddle's does (the puddle gives it with `ModItem_Give` too).

`ModItem_Press` (from `Player_ProcessItemButtons`) runs a press: the boss fight's rule (`ModBoss_TryUse`, unless the
item is on: see "The boss fight's rules"), `here`, the needs, then `use`, with the error sound for a refusal; it
returns true only for
an `EMPTIES_HANDS` item that was used. `ModItem_LinkCanUse(play, item)` gives the needs to an item that tests them
itself. `ModItem_FormCanUse(form, item)` is what the game asks where it read `gPlayerFormItemRestrictions` (the C
buttons' greying in `Interface_UpdateButtonsPart2`, the pause menu's greyed icons in `KaleidoScope_Update`): a mod
item by its forms, any other by the game's table, which the patch no longer edits. `ModItem_IsModItem` is "one of the
mod's" (Player's item actions, the C buttons enabled everywhere). The game reaches all of these as the item
registry's (`ModItem_*`, allowed by `tools/check_hooks.py`).

**Getting an item.** `ModItem_Give(play, item)` gives one of the mod's items: its pouch flag (which also shows it first
in the pause menu's pouch), then its `given`; `ModItem_Owned(item)` is whether Link has it (its flag: an older version's
bottle slot is emptied into the pouch as the file is read in). Every giver uses them (the fire power's chest and tree,
the first boss's keys, the pickpocketing, the gathering, the shard), and each gives before Link is let go from its
cutscene, so the item can't be used, nor the give lost, in between. There's no single get-item sequence: the shard has
no hold, and the puddle and the gathering give inside cutscenes of their own. The title card that goes with a give is
the kit's copy (`ModBoss_ShowTitleEx`), so the giver goes as soon as it's done.

**Taking one back, and one becoming another.** `ModItem_Take(play, item)` is the counterpart of `ModItem_Give`: its
pouch flag cleared and the item off every C button it was on (whatever it had turned on is its module's to end
first). `ModItem_Replace(play, old, new)` takes `old` and gives `new` through the registry (its `given` run), on every
C button the old one was on (the shard becoming the companion). Both refuse (false) an item that isn't the mod's. The
fruit's eating takes it (`ModItem_Take`), and the shard's awakening replaces it with the companion (`ModItem_Replace`).

**Its own button while it's on.** An item whose owner claims every button while it's on (telekinesis) never has its C
button press reach Player, so `ModItem_Press` never sees the press that should turn it off. `ModItem_PressedOwn(play,
item)`, asked every frame it's on from the owner's `frameInput` row, finds a press of a C button the item is on, uses
it up for everyone else (Player included, who'd turn it on again) and runs it as `ModItem_Press` would (on: no fight
rule, only where and its stop needs, then `use`). True when it was pressed.

**From the game's own giving.** The mod's own item ids are `MOD_ITEM_ID_FIRST` (0xD0) to `MOD_ITEM_ID_LAST` (0xEF),
which no item of the game's has (`z64item.h` stops at `ITEM_CC` and starts again at `ITEM_F0`; a static assert in
`z_mod_item.c` checks it). The patch's `Item_Give` hands an id in that range to `ModItem_Give` (returning `ITEM_NONE`),
and `Item_CheckObtainabilityImpl` answers for it with `ModItem_Owned` (the item once owned, `ITEM_NONE` before, as for
the game's), both before they read anything else; every other id takes the game's own path, unchanged. Every line's
id is there, but nothing is placed yet. A real
placement in a chest, a shop or an NPC's reward also needs what the game's get-item pipeline reads, none of which
exists for a mod item yet:

- a get-item id (`GI_*`) and its `sGetItemTable` row in Player (`z_player.c`): the item id, the bit-packed `field`,
  the draw id (`gid`), the text id and the object. A chest keeps its get-item id in 7 bits of its params
  (`ENBOX_GET_ITEM`), so a chest's must be below 0x80;
- a draw for it: `GetItem_Draw`'s table draws from the get-item object, which Player loads into its own buffer by
  `objectId`; the mod's items have their models in their overlays or the code segment, not in objects;
- its text: the row's `textId` is one byte (the game's own 0x00-0xFF messages), so a mod message (0x3Exx) can't be
  named there as it is; and the text box's item icon is loaded from the game's icon archive by id, which has no
  icon past `ITEM_F2` (`ModItem_LoadIcon` would have to be asked there too);
- for a shop, its `EnGirlA` entry (price, texts, draw); `gItemPrices`, the held item's price, stops long before
  the mod's ids (the price shown for one is 0).

So a chest of a mod item isn't `En_Box`: it's an actor of the mod's own on the give kit's chest of the mod's
(`ModChestMod`, `src/mod_give.h`: A in front of it, Link's opening, the item rising and held up with the mod's own
box), drawing `OBJECT_BOX`'s chest as `En_Box` does and solid through the solid kit. The Zelda maker's runtime does
just that for a project's items (`maker/runtime/src/overlays/actors/ovl_En_Maker_Item/`, its chest kind: its opened
kept by the scene's chest flag, appearing and falling in as `En_Box`'s kinds; maker/README.md, "Items").

### Fresh item ids and old saves

The mod's items have ids of their own (`tools/kit.py list items`): `MOD_ITEM_ID_FIRST` plus the line's place, which
`z_mod_item.c` checks at compile time (so no two share one, and a new line takes the next; 32 fit, to 0xEF). No item
of the game's has one (`z64item.h` stops at `ITEM_CC` and starts again at `ITEM_F0`), so nothing of the game's that
acts on an item id acts on a mod item by mistake.

**Where such an id goes.** An id that can be a mod item's is on a C button (`buttonItems`; its slot,
`cButtonSlots`, is the pouch slot), the pause menu's cursor and name (`cursorItem`, `namedItem`) and equipping
(`equipTargetItem`), and the pouch's shown item. Every table the game keeps by item id ends before 0xD0, so each place
that reads one by such an id asks the registry first (`ModItem_LoadIcon`, `ModItem_LoadName`, `ModItem_Icon`,
`ModItem_IsModItem`, `ModItem_FormCanUse`); the rest compare with one of the game's items, which a mod id never
equals.

`tools/check_item_ids.py` (check.sh) keeps it so: see [Checking changes without a ROM](#checking-changes-without-a-rom).

**The item pool.** The player chooses which of the mod's items are in the game (the patcher page's tick boxes, all on
by default; `mm-mod-patcher.py --pool-off "Name,Name"`, `--pool` to list). Its entries are the lines of
`src/mod_pool.def` (`tools/kit.py list pool`): a tick box's name and its items, one entry for items that are one thing
to the player (the companion, the Sealing and the summoning scroll); `tools/kit.py new-item`
writes an item's line (`--pool-with ITEM_MOD_X` joins another's entry), and `tools/check_item_ids.py` checks every
item line is in exactly one entry, the names (1 to 27 ASCII characters, no comma, unique) and at most 32 entries. The
record (`gModPool`, `ModPoolRecord` in `src/mod_item.h`) is in `mod_item_static`, the ROM only: its magic `WTF-POOL`,
its entries with their names, and the out-of-pool mask, a bit an entry, 0 as the build makes it. The patcher finds it
as it finds the fill table and writes the mask (then the header's checksum), its layout in `tools/fillkit.py`'s
docstring ("The item pool"). The game reads the mask once, at the first ask (`ModItem_InPool`: `gModPoolOut`,
`gModPoolLoaded`). An item out of the pool is never given: `ModItem_Give` and `ModItem_Replace` refuse it (false,
nothing given), so does the give kit (`ModGive_Begin`: no hold-up, no fanfare), and whatever lies anywhere for Link asks
`ModItem_ToGet` (in the pool, nothing of its entry his): the pickup (`ovl_En_Mod_Pickup` gone at once), a DROP or ADD
line's `MODCOND_NOT_ITEM` on one of the mod's (Takkuri's, the gathering relic's, the sword master's journal), a
squash drop. What an old file already has stays his (the pouch isn't touched). The normal route plays the out case
(`route_parts/sakon_drop.py`, `POOL_OUT`: the game's copy of the mask written in RAM, Sakon stomped flat drops nothing,
then back in, he does).

**Old saves.** A file keeps its items' ids on its C buttons and, from older versions still, in its bottle slots;
nothing else saved holds one (the pouch is week event flags, the pause menu's state is RAM, Takkuri steals only
bottles of `ITEM_BOTTLE` to `ITEM_POTION_BLUE`, an owl save is the same `Save`). Version 1 of the mod's save area
(`z_mod_save.c`) changes them, once, as the file is read in (the dispatcher's `onSaveRead`, before the game reads
it): every borrowed id on a C button (all four rows of `buttonItems`) or in a bottle slot becomes its item's own, then
the registry's pouch (`ModItem_OnSaveRead`) moves bottle-slot items into the pouch as it always did. The slots on the C buttons
stay (pouch slots didn't change). The borrowed ids were the Fairy Ocarina (0x05, the shard), the Slingshot (0x0B, the
Stand), the Longshot (0x11, the truck), the Fishing Rod (0x5C, the fruit), the Hylian Loach (0x26, the heli keys),
the default wallet (0x59, telekinesis) and the giant's wallet (0x5B, the gathering). None can be the game's own item
on a C button or in a bottle: the first four are Ocarina of Time's (`Item_Give`'s `ITEM_LONGSHOT`, Kotake's
`GI_POTION_RED_BOTTLE`, puts a red potion in a bottle; Player only holds the rod in hand, from a debug register), no
actor offers a Hylian Loach and no bottle catches one, and the wallets are upgrades that never go in a slot.

## The pouch

- **Where they're kept.** The item registry keeps the mod's items, never the bottle slots (six, and shared with the
  bottles): `z_mod_item.c`, the pouch being the registry's slot in the pause menu, and its pause API the registry's,
  `ModItem_Pouch*` in `src/mod_item.h`, which `tools/check_hooks.py` allows as it does every `ModItem_*`; one flag each
  in `weekEventReg` 99, kept
  through the Song of Time (keep rows of the save-flag registry); its last flag went to telekinesis. The flags are the
  registry's lines' `owned`, in their order (`src/mod_items.def`: an item's place there is its slot number below);
  `ModItem_Give` and `ModItem_Owned` go through them, and an item's own module sets or clears its flag alone with
  `ModItem_PouchAdd`, `_PouchRemove` and `_PouchReplace` (the shard become the companion).
- **C buttons.** A C button holds an item and a "slot", which the pause menu compares when equipping (to move an
  item from one button to another rather than have it twice) and which the game otherwise only uses for bottles.
  The item page's slots are 0 to 23 and the mask page's 24 to 47, so each pouch item gets its own from 48
  (`ModItem_PouchSlotOf`): items equipped from the pouch are told apart like any others. The mask page, which took every
  slot from 24 up for a mask, is patched to stop at 48. The slot is saved on the button, so the registry's list is
  append only.
- **The pause menu's slot.** One more quad on the item page (`QUAD_ITEM_MOD_POUCH`, after the C buttons' markers),
  in the right-hand margin between the grid (which ends at x 96) and the page's edge (120), in the bottom corner,
  level with the bottles' row and below the page's R arrow. It's drawn
  after the grid's icons: the game's "equipped" frame tinted violet as its border (the grid's own slots are part of
  the page's texture, and the margin has none), then the icon of the item it shows (`ModItem_PouchShown`, the line kept in RAM,
  `gModPause`), `ModItem_Icon`, from the item registry. The pouch's pause-only code (`ModItem_PouchCount`, `_PouchShown`,
  `_PouchShowNext`, `_PouchCursorIn`, `_PouchSetCursorIn`) is the pause menu's overlay kit,
  `src/kit/mod_pause_slots.inc.c` ([Memory](#memory)). The C buttons' white markers are put on it for
  pouch items, and drawn while it shows that item.
- **Its cursor.** While `ModItem_PouchCursorIn`, the item page's cursor update hands over to
  `KaleidoScope_UpdatePouchCursor`: left goes back to the grid's last column on the row it came from, right to the
  page's right arrow, A turns to the next item, and the C buttons start the game's own equipping animation from the
  slot, with the item's pouch slot number (refused, with the error sound, over a C button holding the transformation
  mask in use or the mask worn: one test for the three buttons, `KaleidoScope_PouchCBtnHeld`). The cursor is put over it in place of the grid's column and row
  positions (the cursor's units are the page's times 0.8125, offset by 3). Right from the grid's last column, or
  left from the right arrow, enters it when the pouch isn't empty.
- **Moving old saves over.** As a file is read in (the dispatcher's `onSaveRead`, after the save area's version 1
  has given the items their own ids), `ModItem_OnSaveRead` takes any mod item out of the bottle slots, puts it in the
  pouch, and gives the C buttons it was on its new slot number.

## Things on Link's limbs

**The rules.** Whatever the mod puts on Link's limbs (a blade in his hand, a marker on his head, the charm, a hat) is a
line of the wear kit (`src/mod_wears.def`, `src/mod_wear.h`, `src/code/z_mod_wear.c`), asked for every frame it's worn
with `ModWear_On(play, MOD_WEAR_X, scale)`: from a module's `drawLink` row (good for that draw only) or from an actor's
Draw (good for his next draw too). Nothing is ever drawn by hand in Player's draw or his limb callbacks: a `drawLink`
row asks and draws nothing, and `Player_DrawImpl` and the three limb callbacks gain only the wear kit's calls
(`tools/check_hooks.py`'s `LIMB_DRAWS`, which also reads every `drawLink` row's body for drawing). A look Link puts on
himself is begun at its press with `ModWear_Start` (refused for room: the press refused, with the error sound); a look
kept without being drawn is `ModWear_Keep` (a blade sheathed); one drawn on something else at its current matrix is
`ModWear_DrawHere`, as it sits in human Link's hand (its line's `MODWEAR_BODY_HUMAN` place: turn, offset and size; whole
without one), so a blade laid on a rest is the same blade, size and grip as in his hand: the place is in his hand limb's
units, so the drawer's matrix must be too (a rest scales its own down to them, 0.01 of the world's, before it asks). An
update that waits on a look asks `ModWear_Ready` (its look in, asking and keeping nothing), and what's drawn instead of
a look made of an absent piece of another game asks `ModWear_Absent` (it never streams). A blade's flickering aura is
`ModWear_AuraPasses(play, dl, pivotY, prim1, prim2)` from its line's draw, after the blade: the list drawn twice on the
translucent list, each pass scaled and rolled about the blade's axis at `pivotY` at its own rate, in its own prim colour
(the katana's two, `ModKatana_DrawLook`; the awakened Master Sword's, its colours `src/mod_master_sword.h`'s). Start a
line by copying one of `mod_wears.def`'s (`tools/kit.py list wears` lists them), and a blade's look through
`tools/kit.py new-blade` (below).

**A line.** `MOD_WEAR(wear, object, flags, dl, draw)`: its id, its look (an object of the mod's own,
`OBJECT_MOD_*`, streamed while it's worn; `MODWEAR_NO_OBJECT`, gameplay_keep's or the code segment's;
`MODWEAR_HOLDER_OBJECT`, the wearer's own object, segment 6 left as it is), `MODWEAR_STORY` for a look the story gave
him (begun wherever a block holds it; one he puts on himself keeps the margin, `ModObjStream_StartIfRoom`) and
`MODWEAR_XLU`, and a display list or a draw function (the code segment's: an ask is kept by id, never by a pointer
into an actor's overlay; a display list in an object of the mod's own is named through that object's header, which
`z_mod_wear.c` includes, its address segment 6's). Then a `MOD_WEAR_AT(wear, body, limb, flags, sx, sy, sz, x, y,
z, rz, ry, rx)` for each of his bodies it goes on (`MODWEAR_BODY_*`: Player's forms, and the bodies to come, an adult Link's and Mario's): the
limb (`PLAYER_LIMB_*`), `MODWEAR_FIST` (the hand an empty fist round it) or `MODWEAR_ON_SWORD_HAND` (worn only while
the hand holds a sword, an empty fist round it then: a blade drawn in place of the game's), its size along each of the
limb's axes in thousandths (a flat look is the same list squashed), its place on the limb and its turn. A body with no
line doesn't wear it.

**How it's drawn.** The dispatcher's `drawLink` point runs before his skeleton (`ModHooks_DrawLink`, only for the
player Link is), with the kit told its rows are asking (an ask then is good for that draw only); an actor's ask is
kept with its frame and drawn once more after it's gone (actors draw after Player: its grace), by id, so nothing of the
actor's is read after it. Player's draw makes three calls of the kit's (the patch's, in `z_player_lib.c`):
`ModWear_Fist` (`Player_OverrideLimbDrawGameplayDefault`: the left hand drawn as an empty fist round what it holds),
`ModWear_Limb` (`Player_PostLimbDrawGameplay`: each limb's matrix taken as it's drawn for the asks placed on it; a
limb not drawn, the head in first person, wears nothing) and `ModWear_DrawLink` (`Player_DrawImpl`, after the whole
skeleton: each ask at its limb's matrix and its place, segment 6 its look's object and put back after), so a look's
material never touches Link's own display lists. `ModWear_Worn` and the kit's state (`gModWear`: the wears and limbs
at his last draw, the things drawn counted) are what the play test reads. Another skeleton's actor that draws a body
of Link's takes its limbs the same way (`ModWear_LimbOf` from its PostLimbDraw, `ModWear_DrawCaptured` after it).

**Its looks.** `MODWEAR_LOOKS` objects stream at once (the last slot kept for a body's own look, a `MODWEAR_BODY`
line: [Bodies on Link: the body kit](#bodies-on-link-the-body-kit)), each a `ModObjStream` in the actors' heap, polled from the wear
row's `frameInput` (after the blade row's: in stopped time too, since Link's own things don't freeze with the world, so
a blade chosen in a time stop still streams in), kept `MODWEAR_KEEP_FRAMES` after nothing asks or keeps it, then let
go, and forgotten with the scene. Until a look is in, its ask draws nothing (a blade's, his own sword). A look refused
for room stays refused until it's let go. So does one whose object is a piece of another game this ROM wasn't filled
with, story or not: the stream never begins for it ([Pieces of other games: the
fill](#pieces-of-other-games-the-fill)), so its ask draws nothing; and a line never names a place in a piece as its
display list (`tools/check_foreign.py` reads `mod_wears.def` too): its draw function does, asking `ModForeign_Has`
first.

`tools/kit.py list wears` lists the lines. The head marker (his own Gilded Sword's
blade from his own object, squashed flat across his crown: a game blade's flat look as a data line) is asked by the
developer kit's Head marker and by the trial's wearer, the play test's `WEAR_HEAD` (an actor's ask, gone once the
actor is); the charm's is on his head limb at his upper lip. The
flat blades' looks (the gold leaf, the bubble wand, the god's paddle: each its own object of the mod's, generated) are
their lines' flat columns, drawn in his hand while the line is flat; the Fierce Deity's sword laid on a blade rest is a
look of its own (`MOD_WEAR_FD_SWORD_LAID`, no limb: drawn only where it lies, `ModWear_DrawHere`), his hand empty
meanwhile another (`MOD_WEAR_FD_HAND_EMPTY`: no object and nothing drawn, only his hand made a fist), and a laid
blade's look is drawn on the rest the same way, its look kept streamed while it's drawn ([The blade registry, and the blade
slot](#the-blade-registry-and-the-blade-slot)).

## Poses: bends layered over an animation

**The rules.** A pose bends a body's fifteen joints (`MODPOSE_*`: the hips, chest and head, each arm's shoulder, elbow
and wrist, each leg's hip, knee and ankle) over whatever its animation puts them in, as it's drawn: the pose layer,
`src/mod_pose.h`, `src/code/z_mod_pose.c`. Each joint's three angles are about the character's own axes, never its
limb's: x about its right-hand axis (a part hanging down swings forward, one pointing up leans back), y about its
forward axis (outward on either side, the right side mirrored; the middle's lean to its right), z about its up axis
(the middle turns to its left, a limb twists outward). So one pose means the same on every skeleton, Link's in every
form and every person's, however their limbs' axes lie, and an editor's mannequin shows what the game will
(MadMoonMaker's cutscene rig).

- Link posed is `ModPose_Link(play, pose)`, asked every frame it's wanted from the asker's update (a cutscene's, while
  it holds him), the pose the asker's own: the body kit's draw (`ModBody_DrawBegin`, the patch's call) wraps Player's
  limb callback for that frame's draw only, before a body's wraps it in turn. Never his joint table or a limb callback
  of his by hand.
- An actor of the mod's posed is the anim kit's `ModSkel_Pose(skel, pose, limbs)` (`MODSKEL_POSE`), `limbs` its
  skeleton's limb for each joint (0 for one it hasn't): the kit's limb callback lays each bend on after its head's turn
  and its turns from code. Never a limb callback of its own for it.
- Both bend through `ModPose_Limb`: the bend made about the character's axes in the world (its actor's yaw), carried
  into the limb's frame through its parent's matrix (the stack's top before the limb's is built), so the limb turns
  about its own pivot with all it carries. A pose's all zero costs nothing.
- A pose with `straight` at `MODPOSE_STRAIGHT` is the whole stance, not a bend over the animation's. Its arms and legs hang
  straight down before their bends whatever the animation does with them (every skeleton's arm and leg bones run along
  their limbs' x axis: brought down the shortest way), its feet flat and its hands in line with its forearms, so a pose
  looks the same whoever wears it; the hips, chest and head keep the animation's. Between 0 and
  that they're brought part of the way, so a move eases in and out of it. For a move that has to be exact, and a stop
  motion film (MadMoonMaker's puppets), over one held frame of a standing animation.
- `lift` moves the body up from its actor's place (below 0 down: sat, crouched), at its root limb as it's drawn: the
  actor, its shadow and its collision stay on the ground.
- The state between the asker and Link's draw is kept for one frame (`gModPose.linkFrame`), and forgotten with the
  scene (the dispatcher's `pose` row): a pose not asked again is gone the next frame.

## Bodies on Link: the body kit

**The rules.** Link drawn as another body (adult Link now, Mario later) is a line of the body kit
(`src/mod_bodies.def`, `src/mod_body.h`, `src/code/z_mod_body.c`), made his with `ModBody_Become(play, MODBODY_X)`
and asked with `ModBody_Is` (`ModBody_IsAdult`); never his skeleton, his age row (`ageProperties`), segment 0x0E of
his draw or a list Player picked, written by hand (`tools/check_kit_calls.py`'s two body rules: only `z_mod_body.c` and
its overlay kit `src/kit/mod_body_draw.inc.c`, and the giant's two for his age row). His form stays the line's (the human for the adult), so every item, mask, C
button, song and blade is the form's as ever; what a body refuses wherever it is, is its line's standing rules (a
`ModBossBodyRules` of `z_mod_boss_rules.c`, asked with `ModBody_Rules`), and no body refuses a time stop or
the Song of Time (`tools/check_bodies.py`).

**A line.** `MOD_BODY(body, kind, piece, look, form, skeletonForm, sizeNum, sizeDen, taller, tunicR, tunicG, tunicB,
home, wearBody, places, rules, actor, voice)`: its id; `MODBODY_KIND_LIMBS` (a skeleton limb for limb like its form's,
drawn by Player's own draw) or `_OWN` (its own draw); its piece of another game (an object packed for `MODBODY_SEGMENT`,
0x0E: [Pieces of other games: the fill](#pieces-of-other-games-the-fill)); the wear line whose look streams that object
while he's drawn as it (`MODWEAR_STORY | MODWEAR_BODY`, no places: [Things on Link's limbs](#things-on-links-limbs));
his form, and the form whose age row and leg lengths its skeleton matches with the size its row is drawn at; how much
taller it is (the camera's height, `ModAbility_LinkHeight`); his tunic's colour; its only scene (`home`), or
`MODBODY_ANYWHERE`; the wear body things are placed on while he's drawn as it (`ModLink_Body`); a function giving its
places in the piece, which asks `ModForeign_Has` first; its rules; the actor that runs an `_OWN` body
(`MODBODY_NO_ACTOR` for a `limbs` one); and its voice, 0 for the line's form's or the first of a `VOICE` bank of
`src/mod_sfx.def` with 32 lines from it on. `tools/check_bodies.py` checks every column. Whether a body can be made his,
and whether a scene keeps it, asks `ModForeign_Usable` of its piece (the piece in, and every piece of what it's a part
of).

**How it's drawn.** The state is RAM only (`gModBody`): `body`, the logic, set by `ModBody_Become` and ended by a new
cycle, a loaded file, a scene that isn't its home, a flashback or an absent piece; and `shown`, the draw, set with it by
`ModBody_Become` and otherwise only as a scene starts (`onSceneStart`), so the Song of Time's Yes doesn't turn him back
in view. Player's Init takes its age row from `ModBody_Age`; `Player_DrawImpl` asks `ModBody_DrawBegin` before his
skeleton's draw (segment 0x0E lent to the piece's object, the eyes and mouth on 8 and 9, Player's override wrapped so
each list he picks is handed to the body-items kit) and `ModBody_DrawEnd` after it (0x0E given back); his legs' lengths
are the skeleton form's (`ModBody_SkeletonForm`). `ModBody_Drawn` answers once his last draw drew him as the body:
what a cutscene waits on, at most `MODBODY_LOOK_WAIT` frames. An `_OWN` body (Mario) whose look isn't in yet (a
press, a scene's start: a frame or a few, under the press's puff or the scene's fade) is drawn as nothing, never as
Link's own body (`ModBody_DrawBegin` answers NULL; `gModBody.hidden` counts those draws in a row); its actor is in
meanwhile, so its moves run and claim A, B and R: no roll, slash or shield of Link's, seen or not. Its actor is
asked each frame it isn't in, by the body-items kit's `frameInput` (its row before the body kit's, so an actor
spawned that frame moves that frame), only when the heap could hold it (`ModBoss_RoomForActor` with
`MODBODY_OWN_INSTANCE`, agreeing with the spawn's own margin test); when it can't come in (no room for it, or for the
kit's own actor) the body ends at once (`MODBODY_ENDED_ROOM`), and so it does after `MODBODY_LOOK_WAIT` draws of
nothing with its look still out: never Link unseen playing by its rules. Its item says so (the body mask: off under
its puff, and Tatl's `MOD_MARIO_MASK_TEXT_NO_ROOM`).
`ModBody_Become(MODBODY_LINK)` is never refused, even with no room for the kit's code. While he's to be drawn as a body its look is kept
streamed in every form (the body-items kit's `frameInput` row), so a transformation mask taken off draws him as the
body from his first frame back. Each of the patch's calls of the two kits is at its one place
(`tools/check_hooks.py`'s `BODY_SITES`). Its developer tool is Adult Link (`MOD_DEV_ADULT`: in the Temple of Time,
`ModBody_Become` once a scene while it's on; turned off, nothing changes).

**Where its code lives.** The memory rule's ([Memory](#memory)): the code segment's `z_mod_body.c` has the lines,
the state, the queries, the rows and the thin names the patch calls (`ModBody_Age` hands Player's Init the row worked
out when the body was made his). What runs only while a body is Link's (the rest of `ModBody_Become`: the giant and
form refusals, his age row worked out and re-pointed; the draw: the segment lent, the eyes, mouth and tunic, Player's
override wrapped) is an overlay kit, `src/kit/mod_body_draw.inc.c`, compiled into the body-items kit's actor
(`En_Mod_Body_Items`, below) and reached through `gModBodyItem.kit`. `ModBody_Become` spawns that actor when it isn't
in (its Init is passive), so a body can be made his anywhere it's allowed (`MODBODY_REFUSED_ROOM` if the actors' heap
has no room for it). Until the actor is in, a `LIMBS` body (the adult) is drawn as himself, as while its look streams;
an `_OWN` body is never drawn as Link's own body (below).

**Where it's refused, and how it ends.** `ModBody_Become` refuses, in this order, and says why in `gModBody.refused`:
its piece not in the ROM (`MODBODY_REFUSED_PIECE`), a scene that isn't its home (`_AWAY`), a flashback playing in the
scene (`_FLASHBACK`: `ModScene_InFlashback`), Link giant (`_GIANT`), and Link not in the line's form (`_FORM`). The
first three are also what a scene's start asks of a body he has: one fails and the body ends there (`ended`:
`MODBODY_ENDED_PIECE` for the piece, `_AWAY` otherwise), `shown` with it, so he's himself from that scene's first frame;
a new cycle and a loaded file end it too (`_CYCLE`, `_FILE`), and `shown` stays until the next scene starts. An `_OWN`
body whose actor can't come in, or drawn as nothing for `MODBODY_LOOK_WAIT` draws, ends at once, `shown` with it
(`_ROOM`).

**Masks.** The body is drawn, and its age row used, only on the real Link (`ACTOR_PLAYER`) in the line's form. A
transformation mask makes him another form as ever (the Fierce Deity's too): Player's Init runs again, gets the
game's own row for that form, and he's drawn as it, his body still the adult's (`ModBody_Is`). Taken off, Player's
Init runs again in the human form, `ModBody_Age` gives the body's row, and he's drawn as the body once its look is in.
What the adult can't do (the Giant's Mask, the D-Up disguise, the vehicles) is his line's rules, not the body kit's.

**Adding a body.** `tools/kit.py new-body <Name> --piece <foreign piece> --wear-body MODWEAR_BODY_<...>` (with
`--kind limbs|own`, `--skeleton-form`, `--size N/D`, `--taller`, `--tunic R,G,B`, `--home SCENE_*` or `anywhere`,
`--rules`) writes its line from `tools/templates/body_line.def.in`, its look's wear line, its places function in
`z_mod_body.c` from `tools/templates/body_places.c.in` (the piece's `SKEL`, `EYES` and `MOUTHS` for a `limbs` body, its
strides read from the piece's header) and its declaration in `mod_body.h`, and checks them with
`tools/check_bodies.py` before writing anything; `tools/kit.py list bodies` lists the lines. Beyond each column's
range, `check_bodies.py` holds that a body is the human form's, its home a scene of the game's or of
`src/mod_scenes.def`, its wear body none of the forms' own, its places function declared and never `NULL`, and a
`limbs` body's places the piece's own names, from the piece's header, included by `z_mod_body.c`.

**In the play test.** `tools/playtest/route_parts/body.py`: on a ROM without the piece the Adult Link tool is refused
for it (`BODY_ABSENT`); with it, refused in the Trial Field (`BODY_AWAY`), and at home as a Zora, in a flashback and
giant (`BODY_GUARDS`, which also walks the child down the pedestal's dais); then adult at the pedestal, whole (his
height and ledge reach the Fierce Deity's row times two thirds, his scale the human's, his look in: `BODY_ADULT`),
down the dais no faster than the child and taller (`BODY_WALKS`), through the Zora Mask and back (`BODY_FORM`: headless only, Rice drawing the change's motion blur black), kept
into the hall (`BODY_KEPT`) and ended in the Trial Field, his look let go (`BODY_LEAVES`). The memory route measures
the Temple's two rooms with him in them, the katana and the charm on him (`TEMPLE_ADULT`).

**A body with its own draw.** An `_OWN` line (Mario) has no skeleton of the game's: its `skeletonForm` is -1, so its
age row is its form's own, unscaled, and its size is the height it's drawn at over the game's; its voice offsets
Player's (`voiceSfxIdOffset`). Its actor (the line's `actor`) is spawned by `ModBody_Become`, or by the body-items
kit's Init when a scene starts with the body shown, and sets three pointers of `gModBody` in its Init and clears them
in its Destroy: `own` (the draw: `ModBody_DrawBegin` lends it segment 0x0E, calls it and draws no skeleton of
Player's), `step` (the body row's `post`: after Player's update) and `move` (the body row's `frameInput`: before it).
Spawned with too little left in the actors' heap (`ModObjStream_MarginKept`), it's killed at once and the body is
refused (`MODBODY_REFUSED_ROOM`). What the logic asks of the draw and the draw answers is `gModBodyOwn` (`mod_body.h`).
Its draw is the one writer of Player's places but his own (his body parts, hands, focus and feet: `BODY_PLACES` of
`tools/check_kit_calls.py`, owned by `src/kit/mod_mario_draw.inc.c`), so what the game reads from them stays true.

**Mario's body (phase 8).** `MODBODY_MARIO` is the first `_OWN` line: `sm64_mario` drawn by `En_Mod_Mario` at 46
world units for SM64's 150 (`46/150`), his look `MOD_WEAR_BODY_MARIO`, his rules `gModBodyRulesMario`. Its overlay's
kits are part B's three:
- `src/kit/mod_anim_stream.inc.c` (`src/mod_anim_stream.h`), `ModAnimStream`, the general one: an animation of
  fixed-size rows in an uncompressed file of the ROM (here `sm64_mario_anims`, one 128-byte row a frame), its head read
  at `_Play` and one row a tick read at `_Step` by a DMA waited on there (`DmaMgr_RequestSync`: never in flight under a
  draw or a Destroy), 1.5 rows a tick at an animation's own rate (SM64's 30 a second at the game's 20), looped to its
  `loopStart` or held on its last row (`_Done`), `_At` for a frame a step reached (a blow's, a footstep's). No blend: SM64
  snaps.
- `src/kit/mod_mario_pick.inc.c`, the step (`gModBody.step`): the moves' ask (`gModBodyOwn.ask`, `askFlags`, `askSpeed`,
  `hands`, `swell`, cleared after) or, with none, the fallback from Player's own state after his update (dead, swimming,
  climbing, a ledge, knocked back, in the air, landing, walking or running at SM64's rate for his speed, else the idle
  cycle; phase 9's Player states no move covers: drowned under water when the air timer ran out (SM64's struggle, then
  its sinking, its DROWNING line at the struggle's start) or dying there otherwise, and burning in the air (the lava
  boost, its ON_FIRE line as it begins). Phase 9's other picker lines (the hard knockbacks, the electric shock, the
  deaths on his back, front or electrocuted, the water's knockbacks, the panting at critical health) were cut at the
  join for memory, the cut order's third, as far as the gate needed: those states are drawn in phase 8's nearest poses
  again; MM has no crawlspace, so SM64's crawl lines wait for a move of his own), then the blink and the swell's timer,
  and the answers (`anim`, `frame`, `done`, `rows`, `eyes`). `lean` and `look` are the moves' to keep (0 at rest).
- `src/kit/mod_mario_draw.inc.c`, the draw (`gModBody.own`): MM's opaque setup (2-cycle, fogged) with one light, his
  20 parts depth first at their joints and this frame's row (SM64's Rz Ry Rx; the root's x and z never moved: his place
  is Player's, but where the moves ask `MODBODYOWN_ROOT_XZ`, latched in the step as `rootXZ`: a ledge's climb up, whose
  rows carry him over its lip), the whole body's tilt and lift (`gModBodyOwn.pitch`, `roll`, `lift`: a swim's pitch, a
  slide's lie, put on before his size), the torso's lean, the head's turn (the moves' `look` and Player's `headLimbRot`), a blow's fist or foot
  swollen, his eyes and hands by variant, and the places written as each part is placed; `ModMario_AnimAt` (an
  animation's head, asking `ModForeign_Has`; kept as the offset over 16 in a u16) and `ModMario_Voice` (a line of his,
  asking `ModForeign_Usable`). His far body (phase 9): `ModMarioDraw_PickLod`, from En_Mod_Mario's update (not frozen
  in a time stop), wants it (`ModMarioBody.farWanted`) by Player's own rule for Link's (projected z at least
  `MOD_MARIO_FAR_Z`, no cutscene) or the developer kit's `MOD_DEV_MARIO_LOD`, never in a fight (`ModBoss_FightOn`) and
  only with its piece (`ModForeign_Has`). Its code is an overlay of its own, En_Mod_Mario_Far, a move family's kind of
  actor (B1 built it into En_Mod_Mario; the join moved it out for the memory gate, which had cut it): wanted, it's
  spawned as his child only with room for its overlay, its instance and its piece (`ModBoss_RoomForActor`; refused,
  counted in `farRefused` and asked again `MOD_MARIO_FAR_RETRY` frames on, he's drawn near), one at a time
  (`farActor`). It streams `sm64_mario_far` (`ModObjStream_StartIfRoom`) and, once it's in, hands the draw its hand
  (`ModMarioBody.far`, a `ModMarioFarHand`: each part's far list and its segment swap, the body kit's own precedent for
  overlays that can't call each other). Not wanted, he's drawn near at once and the far actor goes after
  `MOD_MARIO_FAR_LINGER` frames (two in a fight, the last far frame drawn before its piece is freed). Drawn far, the
  parts but his head take the far piece's lists (no `LodLimb`: his parts are his own tree), segment 0x0E put at the far
  piece around them and back at the lent look for his head and after by the body kit's own overlay piece
  (`src/kit/mod_body_segment.inc.c`, `ModBodySegment_Own`: an OWN draw's one way to that segment, inside the kit's lend,
  compiled only into the far overlay).

The rule: an OWN body's animation is asked through `gModBodyOwn` and streamed by `ModAnimStream` in its step, never by
a moves file itself. The developer kit's Mario (`MOD_DEV_MARIO`) asks for him once a scene while it's on and for Link's
own once as it's turned off; the play test's `MARIO_BODY_TRIAL` (`route_parts/mario_body.py`) uses it.

**An OWN body's water.** Player's swim reads his age row's water depths (`ageProperties->unk_24` .. `unk_30`: when he
starts to swim, floats, leaves the water and surfaces), sized for the human; an OWN body that's smaller gives its own
in `gModBody.ownWater[4]` (0: the form's own kept), put on the age row the body kit hands Player
(`ModBodyDraw_Become`), never written in Player's.

**Mario's move families (phase 9).** His moves past the core's (swimming, ledges and poles, the slides and the dive)
are three overlays of their own, one up at a time: `En_Mod_Mario_Swim`, `_Climb` and `_Slide`, each a family of
actions (`MOD_MARIO_FAMILY_OF(act)`: 41-50, 51-59, 60-79), spawned by the core (`MarioMoves_Family`, from the lanes'
triggers) only after `ModBoss_RoomForActor`, with `ModActor_Spawn(..., MOD_SPAWN_ALL_ROOMS)` as En_Mod_Mario's child,
the one up killed first (kill, then spawn: two never held at once). Refused for room, he stays on the core's moves
(Player's own swim, slide or climb), `roomRefused` counts it, `MOD_MARIO_REFUSED_ROOM` is set and it's asked again
after `MOD_MARIO_FAMILY_WAIT` frames; the developer kit's `MOD_DEV_MARIO_NO_FAMILY` refuses every family, to play that
path. A family's Init sets `ModMarioMove.family` (its step), `familyActor` and `familyKind` in its parent's moves
(`src/kit/mod_mario_family.inc.c`), its Destroy clears them while they're still its own, and its update kills it when
its parent's gone, he isn't drawn as Mario, or it's gone `MOD_MARIO_FAMILY_IDLE` frames unused. Each frame the core runs
an action of a family's range through the pointer (`MarioMoves_RunFamily`), before its ground and air code, which run
only for its own; with none up it falls back to the idle or a fall. A step returns the next action, asks a blow
through `blowing` and drives Link itself; the core finishes the frame (`MarioMoves_Finish`: the squash, the fall's
scale, the powers, the blow, the animation's ask for its own actions, the tilt). The pointer is the body kit's own
precedent (`gModBody.own`, `step`, `move`: an overlay's function named by an overlay that loaded it, set in its Init
and cleared in its Destroy, never called once it's gone), so the families cost nothing while he's on dry ground.

### On another body

What a body holds in place of the human's lists is the body-items kit's (`src/mod_body_items.def`,
`src/mod_body_item.h`): a list Player picked for the human mapped to one of the body's
roots (the map, reached from the body kit's wrapper of Player's override), the sheath's states, frames round the game's own draws of a held thing (`ModBodyItem_FrameBegin`
and `_FrameEnd`: a bottle, a mask, the bow's string) and the places the game reads in a hand (`ModBodyItem_Vec`: the
nocked arrow, the hookshot's), and each blade's look on the body (`ModBodyItem_BladeLook`); what the piece has no list
for is a wear placed on the body's wear body. For Link's own body every call answers as if it weren't there.
`tools/check_body_items.py` checks every line.

Where its code lives is the memory rule's ([Memory](#memory)): the code segment has only the names Player's draw and
the blade registry ask (`src/code/z_mod_body_item.c`, each a call through `gModBodyItem.kit`, answering as for Link's
own body while it's `NULL`) and the module's two rows. The lines and the code behind the names, with the body kit's
own (`src/kit/mod_body_draw.inc.c`), are an actor's overlay, `En_Mod_Body_Items`
(`src/overlays/actors/ovl_En_Mod_Body_Items/`), spawned by the `frameInput` row while Link is to be drawn as another
body (`gModBody.shown`), or by `ModBody_Become`, and gone once he isn't: one at a time, its Init setting the kit and
its Destroy clearing it. So the map costs the actors' memory nothing in every scene but the body's home.

## The blade registry, and the blade slot

**The rules.** Every blade Link swings on B is a line of the blade registry (`src/mod_blades.def`, `src/mod_blade.h`,
`src/code/z_mod_blade.c`), started with `tools/kit.py new-blade` (its line, its icon and name's module,
`tools/blade_<name>.py`, and its line in `tools/gen_item_textures.py`'s `BLADES`), append only: a line's place is its
id, kept in every file. It's given with `ModBlade_Give`, taken with `ModBlade_Take`, turned into another with
`ModBlade_Replace`, chosen with `ModBlade_Choose`, and asked about with `ModBlade_Owned`, `_Chosen` and, for what's in
his hand now, `ModBlade_InHand(player)`; a story that gives a blade (a boss's reward) asks `ModBlade_OwnedSaved`, the
save's answer with the All blades tool aside. No file of the mod's but the registry's names the game's swords
(`ITEM_SWORD_*`, `PLAYER_IA_SWORD_*`, `PLAYER_MELEEWEAPON_SWORD_*`, `EQUIP_VALUE_SWORD_*`: `tools/check_blades.py`); a
boss reasons over a blade's ability line (`MOD_ABILITY_BLADE`), a hit's source (`MODBOSS_SRC_IS_BLADE`). A blade's
look is a wear (above), and its effects an actor of their own (its `fx`, or `fxFlat` while it's flat:
`ModBlade_FxOf`, an actor started with `tools/kit.py new-actor <Name> --kind blade_fx --blade <line> [--flat]`),
never code in the registry. `tools/kit.py list blades` lists them.

**A line** (`mod_blades.def`'s header has each column): the game's item it is (the Great Fairy's Sword, the Fierce
Deity's), Link's own sword as equipped (`MOD_BLADE_ITEM_OWN`, line 0, so a zeroed save chooses it) or `ITEM_NONE`
for one of the mod's, with its icon and name in `mod_item_static`; who owns it (`MOD_BLADE_OWNED_GAME`: as the game
has it; `_BIT`: its bit of `modSave.bladeOwned`); its flags (`CHOOSE`, offered in the slot; `TWO_HANDED`; `NO_DULL`;
what a stomp does, `FLATTENS`, `REFUSES` or `AWAKENS` into its `awakensTo`; `FORM_FD`, the Fierce Deity's own, never
offered; `TAKES_SPIN`, its `fx` taking a charged spin over); its look and flat look (wears, or `MOD_WEAR_NONE`: the
game draws its own blade); its size, reach, damage (a blow's, a jump attack's or a spin's, a flat one's: 0 is the
game's), hit source, its effects' actors (`fx` while it's whole, `fxFlat` while it's flat) and its ability line's
fight rule and `MOD_CAN_*` flags. `tools/check_blades.py` checks each line's columns and that its flags make sense
together (an `fxFlat` only on a line that flattens, never its `fx` too, no actor the effects of two lines), and that
every file that reads the lines (`MOD_BLADE(`: `mod_blade.h`, `z_mod_blade.c`, `z_mod_ability.c`) names its columns
in order; `tools/check_abilities.py`, `tools/kit.py new-blade` and the play test read them by name.

**On B.** The save keeps the game's own sword on B; the chosen blade is put on it at one read,
`Inventory_GetBtnBItem` (`ModBlade_BItem`): human Link with a sword of his own on B and a two-handed blade chosen
swings the Great Fairy's Sword's moves from B (not while he's jinxed). A one-handed blade keeps his own sword's moves,
its look drawn over his fist (the blade row's `drawLink` asks it). Everything downstream reads what's in his hand
(`ModBlade_InHand`): his blow's damage (`ModBlade_Damage` in `func_8083375C`), his sword's reach (`ModBlade_Reach`),
the Razor Sword's dulling (`ModBlade_Dulls`) and the boss kit's hit source (`ModBlade_Source`, from `ModHit_Source`),
each the game's own where the line has 0 or there's nothing in his hand. B's icon is the blade's
(`Interface_LoadItemIconImpl` asks `ModBlade_LoadIcon` for B: a mod blade's from `mod_item_static`, a game line's its
item's), reloaded by the row's `frameInput` whenever the blade he swings changes. So a choice takes effect at once.

**The Master Sword.** Its line (`MOD_BLADE_MASTER`, owned by its bit) is given only by the pull in the Temple
(`Obj_Master_Sword`, above: "A seal seen through"), owned and chosen through the Song of Time. Its look
(`MOD_WEAR_MASTER_SWORD`, and `_HELD` in both hands at the pull) is drawn by `ModMasterSword_DrawLook`
(`src/code/z_mod_master_sword.c`: the wear table names its draw, so it's the code segment's) from the piece
`oot_master_sword`, Ocarina of Time's sword alone, streamed only while it's worn. On a ROM without the piece its look
is refused (the wear kit's slot held, `noRoom` for the piece) and the game draws his own sword: nothing crashes, and
no fist is made for a look that isn't there.

**The awakened Master Sword: its blows, and its ghost blades.** Its line (`MOD_BLADE_MASTER_AWAKENED`) hits harder than
any other: 6 a blow, 12 in a jump attack or a spin, under a hit source of its own (`MOD_SRC_MASTER_AWAKENED`, a
blade's: `tools/check_blades.py` fails two lines that share a source and not their damage, so a harder blade takes a
source of its own). A boss weighs it by `hurt.source` ([the boss kit](boss-kit.md)): by damage, or 3 a blow where it
counts blows. Its effects' actor (`ovl_En_Mod_Master_Fx`, its `fx`) is the watcher while it's in his hand: it reads
his swings through the swing kit (`ModBladeSwing_Kind`: `MODBLADESWING_SLASH`, `_JUMP_AIR` a jump attack's blow in
the air, `_JUMP` its landing, `_SPIN`) and throws a ghost blade, a second actor of the same overlay
(`EN_MOD_MASTER_FX_GHOST` params), on every slash and on a jump attack's landing, never on a spin nor the blow in the
air: no magic spent, its numbers `z_en_mod_master_fx.h`'s (`EN_MOD_MASTER_FX_GHOST_*`). It flies from the blade's edge
along his facing, aimed once at his Z target's focus when he has one; lives `_LIFE` frames, its last `_FADE` fading
and harmless; at most `_MAX` are up, a fourth fading the oldest at once. Its blow (`DMG_SWORD`, `_DAMAGE`: each
enemy's own Sword row weighs it; a boss's source `MOD_SRC_GHOST`, not a blade's) is live only past the blade's reach
from him and is held on whatever the blade itself reaches, so a melee blow never takes a ghost's too; it hits whatever
the blade hits (no one spared), pierces, and shatters at a wall, a floor or a guard (`ModBoss_LineBlocked`,
`AT_BOUNCED`; `NA_SE_MOD_GHOST_BLADE_BREAK`). None is thrown while he's giant, held, in a cutscene (a real one ends
those in flight), while its power's refused (`MOD_POWER_GHOST_BLADES`), or for a swing made in stopped time (the
watcher missed an update: `refused` and `madeInWorld` counted); a time stop holds the ghosts still, as their own
update. Drawn as a see-through copy of the sword's look inside the game's sword beam, tinted the aura's colours
(`EN_MOD_MASTER_FX_LOOK_SWORD`), or the beam alone (`_LOOK_BEAM`) without Ocarina of Time's piece and always for the
adult, who keeps no look of the child's. The play test reads the watcher's counts (`thrown`, `hits`, `refused`,
`held`, its last blow's `lastHitId` and `lastDamage`) and each ghost's `life`, `look` and `armed`
(`mm.Game.ghosts`).

**The fight's rules.** Each line is a line of the ability registry (`MOD_ABILITY_BLADE`). The row's `frameInput`
asks `ModBoss_Allows` of each line every frame (Player's queries have no `PlayState`): a blade the fight refuses isn't
swung (his own sword is, `ModBlade_Effective`), the slot skips it and greys its icon and name. His own sword is never
refused.

**The blade slot.** The pause menu's Great Fairy's Sword slot (`SLOT_SWORD_GREAT_FAIRY`) is the blade slot once Link
owns an offered blade besides his own sword (`ModBlade_SlotShown`): it shows the blade chosen (`ModBlade_SlotIcon`,
a mod blade's icon through the item registry's two in RAM, `ModItem_IconTex`; drawn squashed while it's flat, grey
while the fight refuses it). A turns it to the next blade he owns and chooses it (`ModBlade_ChooseNext`, the decide
sound; the error sound when there's no other), a refused one skipped; the C buttons refuse (the error sound): the
Great Fairy's Sword is a B blade now, never a C item, and no equip prompt shows (the name stays up). A mod blade's
cursor item and name are `MOD_BLADE_PAUSE_ID(line)`, past every item id and below `PAUSE_ITEM_NONE`: only the slot's
own code and `ModBlade_LoadName` read them (`tools/check_item_ids.py` fails anything else of the game's that reads
the slot's cursor item by id). The slot's code and the name's are the pause menu's overlay kit,
`src/kit/mod_pause_slots.inc.c`, reading the registry through its queries (`ModBlade_SlotItem` the item the slot
stands for, since only the registry names the game's swords).

**Kept in the save** (`modSave`, version 3): the choice (`blade`), the blades owned (`bladeOwned`, the `_BIT` lines'
bits) and flat (`bladeFlat`; his own sword's flat bit is the stomped sword's, `bladeFlatSword`, so a new sword is
whole), all through the Song of Time. Version 3's step moved the katana's old week event bit to its bit (choosing it, as
a file that had it always held it) and took the Great Fairy's Sword off every C button. A new file of the mod's starts
with the Gilded Sword (`ModBlade_OnNewFile`, the story's `onNewFile`).

**Stomps and mending.** `ModBlade_Stomp(play, blade)` is what a stomp does to a line (`MOD_BLADE_STOMP_*`): a line that
`REFUSES` refuses it (the katana); one that `AWAKENS` is awakened into its `awakensTo` (`ModBlade_Replace`: the new line
given if the old one's bit was his, chosen in its place, the old one taken and whole); one that `FLATTENS` is beaten
flat, or was flat already, but of Link's own swords only the Gilded Sword (a Kokiri or Razor Sword, after a theft or the
Song of Time, is unharmed); anything else is unharmed. It keeps the blade note, the line and its answer, taken once with
`ModBlade_TakeStomped(&answer)` (`MOD_BLADE_NONE` when there's none). Its one taker is the sword master in his school
(the body mask quest's lesson: [A game person's talk](#a-game-persons-talk)): a second taker in his school would take it
before him or after him, and one of them would see nothing, so he takes an awakened one too (his double take and bow),
and counts an awakening he never saw by the awakened line his (the bow pending until the mystery block's quest is
begun). A scene's start forgets it, so a stomp elsewhere never reaches him, nor one in his school while his update
doesn't run (his last night, the revolver): a taker counts what it finds as well as what it's told, as he counts a great
blade flat already that he never saw flattened the first time he sees it stomped. Whether a blade is flat is
`ModBlade_Flat(blade)`, whether any blade Link owns is `ModBlade_AnyFlat()`, and a table asks either as a `ModCond`
(`MODCOND_BLADE_FLAT`, its `item` the line or `MODCOND_BLADE_ANY`). The play test reads what nobody takes:
`gModBlade.stomps`, the stomps counted, and `stompAnswer`, the last one's answer. A flat blade stays flat through the
Song of Time (the user's decision), and is whole again three ways, each the row's `frameInput`'s: his own sword's flat
bit is the stomped sword's (`bladeFlatSword`), so another sword of his own equipped is whole; a flat line that isn't his
any more (Takkuri's theft) loses its flat bit, so bought back it's whole; and a blow of it on a mender
(`MOD_ACTOR_MENDS_BLADES`: owl statues, gossip stones) mends it (`ModBlade_Mend`: a chime, `NA_SE_MOD_BLADE_MEND`, and a
grey puff at the mender; `gModBlade.mends` counted for the play test). Menders are `AC_HARD`: the game never applies a
blow to them, so the row's `onHit` never sees one; `ModBlade_Mend` reads the blow from his sword's own hit quads
(`meleeWeaponQuads`: `AT_HIT` and the actor it hit) as the frame's collision pass left them, before Player's update
clears them. While the blade on B is flat (`ModBlade_BFlat`: `ModBlade_OnB`, the blade B swings in his form) B's icon is
drawn squashed to half its height (one line of the patch's in `Interface_DrawItemIconTexture`), as the slot's is.

**The laid blade.** A blade laid down (on a blade rest, its one user) is the registry's, in RAM:
`ModBlade_Lay(blade, form)` as Link is in `form`, `ModBlade_Unlay()` to take it back, nothing else writing
`gModBlade.laid` or `laidForm`. While Link is in that form `ModBlade_InHand` answers `MOD_BLADE_NONE` for it, so its
look, its effects' actor and its damage go with it; in another form his hand holds what that form holds (the Fierce
Deity's sword laid as him stays laid while he's human). It's never taken from him (owned and chosen throughout, its
icon on B), and a scene's start forgets it. How a laid line lies is `ModBlade_LaidLook(blade, &objectId, &drawId)`:
its look now (a wear, flat or whole), the Fierce Deity's sword's laid look (`MOD_WEAR_FD_SWORD_LAID`), or the game's
get-item model of the Great Fairy's Sword or his own sword as equipped (its object and draw id, the Master Sword's
stand-in his own sword's); a look made of a piece the ROM hasn't (`ModWear_Absent`: the Master Sword's, plain or
awakened, without Ocarina of Time's) falls to his own sword's model too, so the mat never lies empty.

**The blade rest** (`ovl_Obj_Blade_Rest`, a solid piece with a behaviour of its own: `tools/kit.py new-actor --kind
solid`, its mat `tools/gen_solid_pieces.py`'s `ObjBladeRest`) is a straw mat in the sword master's school (an
unconditioned place line), and the trial's in the Trial Field with a gossip stone beside it. It reads the body mask
quest itself: nothing (undrawn, no collision, no claim) until the sword master has asked to see a blade stomped flat
(the quest's step 3, `OBJ_BLADE_REST_QUEST_STEP`), so it's there in the visit he asks, and stays. On it or beside it
facing it (`OBJ_BLADE_REST_ZONE`, `_FACING`), his blade sheathed (the Fierce Deity's never is: the game keeps it in his
hand, so his is laid from it, and while it lies there the rest's Draw asks `MOD_WEAR_FD_HAND_EMPTY`, his hand an empty
fist) and Link free to act (`OBJ_BLADE_REST_LAY_NEEDS`: human or the Fierce Deity, on his feet), A is the rest's
(`MODINPUT_OWNER_BLADE_REST`, "Drop": above the charm's jump, below every claim a vehicle's door makes): its press holds
him for the game's put-down (`ModHold_Begin`, `MOD_HOLD_ANIMATION`, the link-act kit) and lays the blade B swings in his
form (`ModBlade_OnB`, `ModBlade_Lay`) at `OBJ_BLADE_REST_LAY_AT`. While it lies there, in that form within
`OBJ_BLADE_REST_LEAVE`, B is the rest's ("Return", so he never swings an empty hand) and takes it back, but never while
he's disguised (B is the disguise's ability then: `OBJ_BLADE_REST_RETURN_NEEDS`); wherever the rest's claim isn't made
(a time stop freezes it, a disguise has B) the registry's row takes B from Player (`ModInput_Take`,
`MODINPUT_OWNER_BLADE`) while the laid line is on B in its form, so he never swings the laid blade. It comes back by
itself once he walks past `OBJ_BLADE_REST_LEAVE`, chooses another blade in that form, or it isn't his any more. The
stomp is the charm's landing on its top (`ModLink_Contact`, a solid's) from `OBJ_BLADE_REST_STOMP_HEIGHTS` of his height
or more (`ModLink_Landed`, from the fall's peak: half the charm's held jump), seen the frame after; the registry answers
it (`ModBlade_Stomp`) and the rest shows the answer for `OBJ_BLADE_REST_SHOW_FRAMES`: beaten flat (the whole look
squashed down, then the flat one, its look streamed in before the stomp: `ModWear_Keep`), already flat (a puff),
unharmed (a clang and a hop), the katana's refusal (a purple flash, it rises turned to Link and throws him back a heart
with the kit's safe knockdown, `ModStrike`, back in his hand), or the Master Sword awakening. A lower landing, or one
without the charm, rattles it.

The awakening (`OBJ_BLADE_REST_WAKE`) is a show on the normal camera, no cutscene: from the stomp's frame Link is held
still (`ModHold_Begin`, `MOD_HOLD_ANIMATION`, when he can be: `OBJ_BLADE_REST_WAKE_NEEDS`, the put-down's needs but A
and the controls, which the stomp's landing has; `held` says whether it has him), a white flash and the stomp's clang;
the Master Sword (`woke`) rises and rolls on the mat while the awakened look streams in (`ModWear_Keep`). At
`OBJ_BLADE_REST_WAKE_FLARE`, once the look's in (`ModWear_Ready`) or its piece absent (`ModWear_Absent`: at once), and
`OBJ_BLADE_REST_WAKE_WAIT` frames past it at most, comes the flare (`flare`, its frame): the awakened sword drawn in its
place, growing from the Master Sword's size to its own (`grow`, thousandths: their lines' size columns) a little past it
and back, a blue flash, `NA_SE_MOD_BLADE_AWAKEN`, red sparkles (`ModFx_Burst`), the object's burst
(`gModOotMasterSwordAwakenedBurstDL`, scaled up and faded over `OBJ_BLADE_REST_WAKE_BURST_FRAMES`), dust and a small
quake. Then it settles onto the mat and lies there (LAID) at `OBJ_BLADE_REST_WAKE_FRAMES` from the start, counted from
the flare, and lets Link go. Without the piece the show is whole, the mat showing his own sword's model. It holds Link
only for the put-down and the awakening, and a time stop ends either at once (their hold an animation's, whose actor
keeps updating in stopped time); everything else it does runs from its update, so stopped time freezes it.

**The struck notes.** A blow of Link's blade (his weapon's quads, `DMG_SWORD`) on an actor with `MOD_ACTOR_BREAKABLE`
(bushes and grass, pots, flowerpots, Keaton grass) is noted by the row's `onHit` as the frame's collision pass
applies it, its damage left as it is: up to `MOD_BLADE_STRUCK_MAX` actors a frame, one note each (`gModBlade.struck`,
`ModBladeStruck`: the actor, only compared; its place at the blow; its id; its kind, `MOD_BLADE_STRUCK_BREAKS`; the
line that struck it), stamped with the frame. An actor reads them from its update the same frame with the swing kit's
`ModBladeSwing_Struck(play, n)` (NULL past the last, or when they're another frame's), never a hit flag off the
actor, which a pot's own update has already broken and killed. The game reaches `onHit` only for a blow of at least
1 damage (or with an effect) on a collider that isn't `AC_HARD`. A scene's start forgets them.

**Its effects' actor.** A blade's effects (the flat blades' gold leaf, bubble wand and paddle) are an actor of their
own, `ModBlade_FxOf(line)`: its `fxFlat` while it's flat (`ModBlade_Flat`), its `fx` while it's whole, 0 for none
then. The row's `frameWorld` keeps it alive while the line is in Link's hand (`ModBlade_InHand`: the blade drawn,
never while it's sheathed or laid), spawned at his feet with its params the line (`MOD_SPAWN_ALL_ROOMS`), one at a
time (`gModBlade.fx`). It counts as alive only while it's the one kept, of that id and its params the line (one static
helper, `ModBlade_FxAlive`, which the spin taken over asks too), so another actor of its overlay (a bubble it blew)
never stands in for it. The actor ends itself the frame its line isn't in his hand (`gModBlade.inHand`) or the line's
effects aren't its id any more (made whole, or flattened): `tools/kit.py new-actor <Name> --kind blade_fx --blade
<line> [--flat]` starts one with that test and writes the line's column (`tools/templates/blade_fx.c.in`:
`ACTORCAT_SWITCH`, so it updates after the frame's collision pass and before Player; at Link's feet; the swing kit in
its struct; everything from its update, its traits row never `TIME_STOP_EXEMPT`, so a time stop freezes it).
`tools/check_blades.py` holds every line's effects' actor to that: one of the mod's own, its profile `ACTORCAT_SWITCH`,
the going test in its Update, its traits row not `TIME_STOP_EXEMPT`.

**Reading a swing: the swing kit.** An actor that reads Link's swings (a blade's effects' actor, the flat blades') does
it through the overlay kit `src/kit/mod_blade_swing.inc.c`, its state (`ModBladeSwing`, the caller's own, in its
instance) in `src/mod_blade_swing.h`; a `blade_fx` actor's template includes both. `ModBladeSwing_Init` from its Init
begins reading from now (a swing already counted is never new to it); `ModBladeSwing_Update` from each update answers
`MODBLADESWING_BEGAN` the update a new swing is seen (the registry's count, `gModBlade.swings`, moved on), and counts
in `frame` the updates it's been under way (1 the first, 0 between swings); `ModBladeSwing_Edge(play, &tip, &base)`
is the blade's edge in the world while a swing is under way with a blade in his hand; `ModBladeSwing_Reaches(play,
actor, radius, height)` is whether that edge reaches an actor's cylinder, on the boss kit's own blade touch
(`ModBoss_PlayerDeflects` with `MOD_DEFLECT_SWORD`: the tip and middle within the radius and a little leeway) tried at
points up its axis, never a second copy of it. All of it is one frame behind Link's pose, on purpose: Player writes his
edge (`meleeWeaponInfo[0]`) and his blade's hit quads as he's drawn, and the next frame's collision pass hits with
them before any actor updates, so what the kit's edge reaches is what the game's own blow reached; a swing's first
edge comes the update after it began, once he's been drawn swinging. The swings are counted as Player's update ends
(the row's `post`): an actor updated before him (`ACTORCAT_SWITCH`, a `blade_fx` actor's) sees a swing a frame late
too, with the edge that goes with it. It's read from its actor's update, so it's frozen in a time stop (and the touch
answers nothing there). Player's weapon fields (`meleeWeaponInfo`, `meleeWeaponState`, `meleeWeaponQuads`,
`meleeWeaponAnimation`, `meleeWeaponEffectIndex`) are read only here and in the registry (`check_kit_calls.py`; the
boss kit's two sites, its jump attack in `ModBoss_PlayerSituation` and `ModBoss_PlayerDeflects`, counted and only
going down). What kind of swing is under way is `ModBladeSwing_Kind(play)`: `MODBLADESWING_SLASH` (a slash or a stab,
standing or moving, a combo's too), `_JUMP_AIR` (the jump attack in the air), `_JUMP` (its landing blow), `_SPIN` (a
spin, half-charged or full) and `_OTHER` (none under way, or another move: a punch, a kick), by Player's own move's
group as the registry counts the swing (one jump attack is two swings, its blow in the air then its landing's).

**A spin taken over.** A blade with `TAKES_SPIN` has its effects' actor (kept alive while it's in his hand, from the
row's `frameWorld`) take a full charged spin over: in the frame B is let go of, before Player sees it, the row's `frameInput`
claims B (`MODINPUT_OWNER_BLADE`) and holds Link for the actor (`ModHold_Begin`, `MOD_HOLD_ANIMATION`), which reads
`gModBlade.spinTaken`. That's why the blade row comes before the input arbiter's and the holds' rows. It's taken only
when the actor said so this frame, from its own update before Player's (`gModBlade.spinReady`, its one write to the
registry's state, cleared by the row each frame: so a frozen or gone actor never takes one, and its own rules, the
fight's and what's in reach, are asked where they belong), while time moves (`!ModBoss_TimeStopped()`), and with the
charge at its cap: `ModBlade_SpinFull()`, the game's own (0.85 once the Great Spin Attack is learned, else 0.45: the
charge stops there). `tools/check_blades.py` holds every `TAKES_SPIN` line's `fx` actor to writing the mark and to
ending its hold in its Destroy (`ModHold_End(play, &this->actor)`), so a hold it took or was handed never outlives it.

The developer kit's All blades counts every offered blade as owned while it's on (nothing saved changes). The play
test's `BLADE_KATANA`, `BLADE_SLOT` and `BLADE_GREAT_FAIRY` (the trial route) play the katana in his hand, the slot and
the Great Fairy's Sword from B; `SECOND_DEFEAT` gives and chooses the katana, the old file's owl save moves its old bit,
and the saves' Song of Time (`SAVES_SONG`) keeps the choice, the blades owned and flat and the Great Fairy's Sword's
slot. The blade rest's steps (`tools/playtest/route_parts/blade_rest.py`, the trial route, in the Trial Field) lay a
blade and take it back with B and by walking away (`BLADE_LAY`), leave B the disguise's alone while Link's disguised
beside it (`BLADE_DISGUISED`: its ability used, the blade still laid), rattle it with a low landing
(`BLADE_STOMP_LIGHT`) and with a high one without the charm (`BLADE_STOMP_UNWORN`: Springs' jump, then the same jump
with it on flattens), stomp each answer (`BLADE_STOMP_UNHARMED`, `_GILDED`, `_ALREADY`, `_GFS`, `_FD`,
`BLADE_KATANA_REFUSES`, `BLADE_MASTER_AWAKENS`: the gold leaf, the bubble wand and the god's paddle each then seen on
his hand, the Great Fairy's Sword stolen and bought back whole, the Fierce Deity's laid as him and stomped as Link),
mend a flat blade on the gossip stone (`BLADE_MEND`) and keep the Great Fairy's Sword and the Gilded Sword flat through
the Song of Time (`BLADE_FLAT_SONG_ON`, `BLADE_FLAT_SONG`: his own sword's flat bit has its own rule, let go once
another sword is his own); `BLADE_REST_SCHOOL` (the normal route) beats the Gilded Sword flat in the school, and the
school's memory moment (`SCHOOL_MOMENT`) is measured with the katana laid on it. The story whole, the rest and the
effects together (`tools/playtest/route_parts/flat_story.py`), stomps for real in the school and writes nothing of the
stomp's outcome by hand: the Gilded Sword's stomp (`BLADE_REST_SCHOOL`, the trial's `SWORDMASTER_CALL`) ends with the
blade drawn and its gold leaf in his hand; `SWORDMASTER_STOMP_FAIRY` (both routes) stomps the Great Fairy's Sword, reads
his verdict box by box and blows a bubble with it; `SWORDMASTER_STOMP_DEITY` (the trial's) lays the Fierce Deity's sword
as him, stomps it as Link, reads his last verdict and his question, and takes the paddle back into his hands.

## Drops drawn to a point: the pull kit

The overlay kit `src/kit/mod_pull.inc.c` (its state `ModPull` the caller's own, in `src/mod_pull.h`) draws the game's
drops (rupees, hearts, magic jars: `EnItem00`, the kind read from its params) to a point. Each is taken with
`ModActor_Take` under the caller's own holder and held still: its update doesn't run, so it neither collects itself nor
runs out on the way. It's drawn faster and faster (`MOD_PULL_START`, `_ACCEL`, `_SPEED_MAX`) and let go at the point,
where its own next update collects it by the game's rule, or let go where it is after `MOD_PULL_FRAMES`. One already
within `MOD_PULL_ARRIVE` of the point is never taken, so its update runs and collects it (taken again as it was let go,
a drop would be drawn every frame and never collected). It draws only what it can reach in a line: nothing solid
between the drop and the point (`ModBoss_LineSolid`), so nothing comes through a floor, a wall or a grate. At most
`MOD_PULL_MAX` are drawn at once, and the caller lets them all go in its Destroy (`ModActor_ReleaseAll` of its holder).

## Actors sent flying: the launch kit

The launch kit (`src/mod_launch.h`, the overlay kit `src/kit/mod_launch.inc.c`, its state `ModLaunch` the caller's own)
flies an actor of the game's: a pot batted into the sky, a rock sent back. The flier is taken with `ModActor_Take` under
its owner's holder and held still while it flies (its update doesn't run: the kit moves it and tumbles it).
`ModLaunch_Sky` sends it up along a yaw, its rise slowing to its top (`ModLaunch_Fly` answers `MODLAUNCH_TOP` with its
rise spent, under a ceiling or by `MODLAUNCH_SKY_FRAMES`, still in the camera's sight so its own update runs once it's
let go); `ModLaunch_Back` straight back at its sender (`MODLAUNCH_HIT` on a body within reach, a wall, or after
`MODLAUNCH_BACK_FRAMES`); `ModLaunch_Fall` down to the ground (`MODLAUNCH_DOWN`). Its owner lets it go with
`ModLaunch_Let` (its update runs again that frame) or `ModLaunch_End` (let go, then killed: a hold is never left on a
dead actor). Walls stop it (`ModBoss_WallBetween`), and its refusals (`ModLaunch_Refuses`: a boss, a fight's claimed
actors, a person, whatever another feature holds) are what nothing of the mod's ever launches. Every call is from its
owner's update, so a flight holds still in a time stop. What may be batted is a trait (`MOD_ACTOR_BATS`,
`MOD_ACTOR_BATS_BACK`: [The actor traits table](#the-actor-traits-table)).

## Enemy chains

A charged spin taken over by a blade's own effects' actor (`MOD_BLADE_TAKES_SPIN`: "A spin taken over" in [The blade
registry, and the blade slot](#the-blade-registry-and-the-blade-slot)) can take Link from enemy to enemy. The next one
is the chain kit's (`ModLinkChain_Next`, `src/kit/mod_link_chain.inc.c`: [Link's dash](#links-dash)), never a search of
the caller's own; the blink there the dash kit's (`ModLinkDash_Try`); the blow a sword's of his (`ModLink_Blow`, asked
the frame after with `ModLink_BlowLanded`). The actor says it's ready (`gModBlade.spinReady`) only while a blink would
reach an enemy (`ModLinkChain_Any`), time moves and no boss fight is on: its hold makes Link unhurtable and keeps a
boss's cutscenes waiting, so in a fight the spin stays the game's own. The registry hands it the hold on Link
(`ModHold_Pass`), and it ends its hold at its end, in its Destroy, and at once in a time stop.

## The developer kit

*The rules for adding one (what it's built on, and what it never does) are adding-things.md, "A developer tool"; this
section is how it works.*

Tools for building and trying the mod's new things and mechanics (`src/mod_dev.h`, `src/code/z_mod_dev.c`, the `dev`
row of the dispatcher), each a line of its registry, `src/mod_dev.def` (`tools/kit.py new-devtool`, `list devtools`),
asked with `ModDev_On(MOD_DEV_X)` wherever it acts. The first is one hit kills. They're turned on and off in two places,
which are the same switches:

- **The title screen.** The file select's Options page has a row of the mod's above the page's window (the
  dispatcher's `optionsMenu` and `optionsDraw`, the `dev` row's): the page's cursor (`sSelectedSetting`: 0 Sound,
  1 Z-Targeting, 2 the kit's) goes through the three with the stick, top to bottom and round again (up from Sound to
  the kit's, down from the kit's to Sound, down from Z-Targeting round to the kit's: the game's two rows alone toggled
  between each other); on it the stick left or right turns the tool it shows on or off, as the stick changes the game's
  own settings, and A shows the next tool. It's one line ("Dev Kit", the tool's name, ON or OFF) in the file select's
  own font (its 16x16 I4 glyphs, as a file's name is drawn, 11 by 12 with a shadow, in the page's matrix so it turns in
  and out with the page), its state pulsing white to cyan while the cursor's on it, as the game's cursor does. Where:
  the page's window is 240 by 160 units about its middle (`FileSelect_SetWindowVtx`, y 80 to -80; a unit is about a
  pixel, screen y 38 to 202), and the game's rows fill it, its title at the top; under it, at screen y 204 to 220, the
  file select draws its controls legend (Decide / Save) every frame of the page. Only the sky is above it, so the row
  is at y 98 to 86 (screen 19 to 32), across the window's middle. The game's rows behave as they did: B keeps the
  options, the stick and A on Sound and Z-Targeting change them, and their draw is untouched (with the cursor on the
  kit's row, both show their settings in white, as a row without the cursor does).
- **The game.** The Developer Kit is a pouch item (`ITEM_MOD_DEV_KIT`, its line in `src/mod_items.def`: allowed in a
  fight, no ability flags, its icon a red toolbox and a wrench from `tools/item_dev_kit.py`) that every file has: the
  `dev` row's `onSaveRead` gives it (`ModItem_Give`) to any file read in without it, a new one or an old one, a vanilla
  save too. Its C button, wherever Link is free (`MOD_DEV_LINK_NEEDS`: no cutscene, text, talk or scene change, alive),
  opens its menu: a box for the tool it last showed, saying whether it's on (its line's `offText` or `onText`, three
  choices: turn it on or off, the next tool, close). The `dev` row's `frameInput` reads the choice as the boss kit
  reads its continue choice (`Message_ShouldAdvance` on `TEXT_STATE_CHOICE`, `msgCtx.choiceIndex`) and goes on in the
  same box (`Message_ContinueTextbox`); while it's up Link stands still (an input owner, `MODINPUT_OWNER_DEV_KIT`, takes
  every button and the stick from Player, as the journal does), in stopped time too. A box doesn't outlive its scene.

**Where they're kept.** For every file and through a reset, in the flash's options page: the one the game keeps Sound
and Z-Targeting in (`gFlashSaveStartPages[8]`, one 128-byte page, written by the file select as its Options page
closes). The game's `SaveOptions` is only its first 6 bytes, and the game writes the rest of the page from whatever its
buffer held (a file's save, mostly): so the kit's bytes are its own from `MOD_DEV_PAGE_OFFSET` (0x40), a magic number
("MDEV"), the tools' bits and their complement, read in with the game's options at the file select's start (`onOptions`:
anything else there, an unreadable page or one never written by the mod, gives each line's default) and written with
them as the page closes. Nothing goes in a file's save or a bit the game reads: `SaveOptions` itself has no spare byte
(`languageSetting` is the game's), and growing it would move every field of `SaveContext` after it. In the game the
menu writes the page itself (read, the tools' bytes and the game's options as they are in RAM written over, written
back: `SysFlashrom_WriteSync`), except while the game is writing a save (`play->sramCtx.status`) or with no flash, when
the change lasts until the console is reset. The bits live in `gModDev.on` (`ModDevState`, in `.data`: each line's
default from the start, for a console with no flash to read), which is what the play test writes.

**One hit kills** (`MOD_DEV_ONE_HIT_KILL`). While it's on, a blow of Link's kills what it hits; off, nothing changes.
What's Link's is `ModDev_ByLink`'s: Link himself; what he holds or held (his bombs, bombchus and kegs, a pot, rock or
crate he threw: the game clears a held actor's parent as it leaves his hands, so the `dev` row's `post` keeps what he's
holding, after Player's update, as his) and the Blast Mask's blast (spawned with no parent: the newest explosive the
frame its timer starts); a collider on his side alone (`AT_TYPE_PLAYER` without the enemy's or others': a thrown pot, an
Octorok's rock or a Deku Scrub's nut his shield sent back, which the game turns to his side); his weapons as the boss
kit tells them (`ModHit_Source`: his sword in any form, Deku, Goron and Zora attacks, the Fierce Deity's, arrows,
magic, the hookshot, and the mod's weapons, which borrow the game's damage bits); something whose parents lead to him
(each parent followed only while it's a live actor: a parent's pointer isn't cleared when it goes); and what the mod
marks as his (`ModDev_MarkLinks`: the disguise mask's tossed bomb, and the colossus Link has become, every frame of its
update, so its blows and steam are his). Never an explosion he didn't set off: the game's explosions (`EN_BOM`,
`EN_BOM_CHU`) hit everyone, and enemies and traps set them off too (a Real Bombchu, a mine, Goht's), so an enemy blown
up by another's isn't killed in one; and never a blow on Link himself. What he held is kept with its id while it lives,
forgotten the frame it's killed (before the game frees it), and for the scene only.

- The game's actors: the `dev` row's `onHit` raises a blow that hurts at all (damage 1 or more after the damage table
  and the element's defence) to the actor's whole `colChkInfo.health` (`ModDev_LinksBlow`), as it goes into
  `colChkInfo.damage` in `CollisionCheck_ApplyDamage`: the one place every enemy's damage comes from, whether it then
  calls `Actor_ApplyDamage` or takes it off by hand. A blow with an effect alone (a Deku Nut's stun) or one a hard
  collider bounces is left alone. A boss of the game's with phases goes down a phase a blow, by its own code (its
  health at 0 is what each phase's end is).
- The mod's enemies and bosses on the kit's health (`ModHealth`, a boss's `ModBossHealth`): `ModHealth_TakeHit` gives a
  blow of Link's (a `ModHurt` whose `byLink` `ModHurt_Read` set, from `ModDev_ByLink`) everything it has left, past its
  scale (`ModBossHealth_HurtByLink`, which a blow of his with no collider uses too: the template's lob he sent back);
  the kit's `ModHealth_Hurt` stops any blow at the next phase's line and holds it while a boss's cutscene can't start,
  so a boss goes down one phase a blow, each phase's end, cutscene and theme its own, never skipped. The second boss,
  who counts blows on his own health, asks `ModDev_ByLink` of what hit him and `ModDev_LinksBlow` with his phase's line;
  the first boss, who takes `colChkInfo.damage` off his own, gets the game's whole 255 from `onHit` and ends each phase
  his own way (his round over, the flyer's crash, the nuke at 1% in the lower arena).
- Out of its reach: the game's actors that take their health from the blow's own damage (`atDmgInfo.damage`) instead
  of `colChkInfo.damage`. Gyorg (`Boss_03`) takes it straight off his health; Goht (`Boss_Hakugin`), while he runs,
  writes it over `colChkInfo.damage` before `Actor_ApplyDamage`. Both take a blow's usual damage with the tool on.

**Boss blows** (`MOD_DEV_BOSS_BLOWS`). While it's on, the boss whose fight is on (`ModBoss_IsFightBoss`) takes a blow of
Link's sword every `MOD_DEV_BLOW_EVERY` frames (30) wherever Link stands: `ModBossHurt_Read`, on a frame no collider of
the boss's was hit, asks `ModDev_BossBlowDue` and hands back a `HIT` of `MODBOSS_SRC_SWORD`, `byLink`, at the boss's
focus, which the boss takes as any blow (`ModBossHurt_Take`, its health, its phases, `holdBlow`): what a play test can't
land by hand, with no aim. A boss on `ModBossParts` is asked it on its soft collider's read alone (the read it keeps:
its hard one, read first, would spend the due blow on a read thrown away), and only with a part of it soft last frame.
The hit isn't read as a sword's would be: its damage is `MOD_DEV_BLOW_DAMAGE` as it is, never the boss's damage table's,
an element's defence's or a clang, and it lands whether or not the boss's collider was up that frame (a boss that
bounces swords, or is out of reach, still takes it): it forces a defeat, it doesn't try a boss's guard. With one hit
kills on too, it's a phase a blow. A boss reads blows only from its own update, and `ModDev_BossBlowDue` says no in
stopped time (`ModBoss_TimeStopped`: a boss gets one update as a time stop begins), and none lands unless Link's free to
strike (`ModLink_CanAct` with `MOD_DEV_LINK_NEEDS`), so a boss that reads blows in a cutscene of its own (the second
boss's bandana) takes none there and skips no phase. Off, `ModDev_BossBlowDue` says no and nothing changes. Its count is
`gModDev.blows`. The play test's `FIRST_DRAG`, `FIRST_DEFEAT` and `SECOND_DEFEAT` turn both on through `gModDev.on`: the
first boss's flyer to its crash and the lower arena's drag, the first boss out of the lower arena to his finale (a line
a blow), then the nuke, his statue and his keys held up (the give kit's) and in the pouch by their box, and the second
boss through his bandana to his defeat and the katana; each turns them off as the cutscene that ends it begins, and no
blow lands after.

**Springs** (`MOD_DEV_SPRING`). While it's on, Link has the charm's moves without the item
(`ModCharm_Moves`, `src/mod_charm.h`): held A jumps him `MOD_CHARM_HEIGHTS` (3) of his height in his own
form wherever his A would roll or do nothing (`ModLink_JumpOnA`, the developer kit an idle owner of A: a tap rises
about one, the cut `MOD_CHARM_CUT`), he bounces `MOD_CHARM_BOUNCE` of his height off any body that counts as he
comes down on it (`ModLink_StompBounce`), and no fall hurts him (`ModLink_FallScale(play, 0)`): tried with no item, no
fight rule (a developer tool is exempt) and no squash (only the item squashes what he lands on). Talking, opening,
the lock-on's jump attack, the sidehop and the backflip stay Player's. Off, it asks nothing. The trial route's moves steps turn it on.

**Squash target** (`MOD_DEV_SQUASH_TARGET`). While it's on, whatever Link locks on to is squashed flat
(`ModSquash_Stomp`'s squash, its immunities kept: "Squashed flat"), once a lock: again only when he locks on to
something else, or to it again after letting go. It's the `squash` row's `frameInput`, so it works in stopped time (a
squash there only marks it, its look and blow waiting for time) and with no stomp that could land: how a person's line
is tried, and how the play test squashes. Off, it asks nothing.

**All blades** (`MOD_DEV_ALL_BLADES`). While it's on, every blade the blade slot offers counts as owned
(`ModBlade_Owned`), so the slot shows and chooses blades whose story hasn't given them yet; nothing saved changes (a
story that gives one still asks the save, `ModBlade_OwnedSaved`: the second boss plants the katana as before), and off,
each is owned as the save has it again (a choice of one he doesn't own falls back to his own sword, `ModBlade_Chosen`).

**Head marker** (`MOD_DEV_HEAD_MARKER`). While it's on, the `dev` row's `drawLink` asks the wear kit's head marker on
human Link's head (`ModWear_On`), a wear on a limb other than a hand, hidden in first person with his head. Off, it's
never asked.

**All songs** (`MOD_DEV_ALL_SONGS`). While it's on, every line of `src/mod_songs.def` counts as learned
(`ModSong_Learned`), so a song is played before the story that gives it; its flag is left as it is (nothing saved
changes: `ModSong_Recall` and `ModSong_Teach` still set it), and off, each is learned as the save has it again. The
trial route plays the Prelude of Light through it on a ROM that can't give the flashback (the hollow ROM), turning it
on for the step and off after (`route_parts/prelude.py`).

**Adult Link** (`MOD_DEV_ADULT`). While it's on, the `dev` row's `frameInput` asks the body kit for the adult once a
scene (`ModBody_Become(play, MODBODY_ADULT)`, its refusals the kit's: no piece, not the Temple, a flashback, the giant,
not human), so adult Link is tried before the story's pull makes him ([Bodies on Link: the body
kit](#bodies-on-link-the-body-kit)). Off, it asks nothing, and the body stays as the story's ends leave it.

The play test turns one hit kills on through `gModDev.on` (`mm.Game.set_dev_tool`), in the trial's fight room after
its first enemy: a second of the template's enemies there (switch flag 0x03, facing the far wall) dies from the first blow that
lands (never a red flash while it lives), and the tool's turned off again (`step_trial_dev_kit`). Before the trial's
file is made it goes to the title screen's Options page (`step_options_dev_kit`): Options chosen from the main menu,
the page's cursor up from Sound to the kit's row, where the stick right turns one hit kills on (`gModDev.on` changes)
and right again off; the page is looked at with the row showing (the rendered pass's numbers, and with the CI build's
`play_test_frames` its frame, "the Options page: the developer kit's row", where the row's place is seen), then B keeps
the options and the main menu's cursor goes back round to file 1, whatever happened on the way.
