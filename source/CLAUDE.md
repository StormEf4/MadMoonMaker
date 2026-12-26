# The Majora's Mask mod kit

- A kit for making mods of Majora's Mask (N64, US 1.0) on the zeldaret/mm decomp, and the base MadMoonMaker is built
  on. A checkout builds a ROM that plays like the plain game with the kit in; a mod adds its things with the kit's
  commands. See README.md (installing, and a first thing) and docs/how-it-works.md (how it works).
- To add anything (an actor, a boss, a module, an item, an ability, text, music, a model, a title card, a HUD hint,
  saved state...), follow its checklist in docs/adding-things.md, which also has the kit on one page.
- MadMoonMaker, the Zelda maker built on the kit, is in `maker/`: its rules are maker/CLAUDE.md, and where it stands,
  how to set it up and what its owner decided, maker/HANDOFF.md.
- This repository is public (MadMoonMaker, whose site is built files at the repository's root; this folder, `source/`,
  is the code). Nothing of a ROM, no frame of a game, no name or address of a person and nothing of another project goes
  into it, on any branch.
- The docs came with the kit from the mod it was first made for and keep its examples in plain words (the first, second
  and third boss, the companion, the charm, the truck, the gathering...): those aren't in this kit; the kit's pieces and
  the rules they show are here.
- Where things are written down. Each rule has one home: change a rule there, and here only its line.
  - docs/adding-things.md: adding a thing, its checklist and its rules;
  - docs/boss-kit.md: the boss kit;
  - docs/how-it-works.md: how the parts work, and the checks;
  - docs/github-build.md: CI;
  - tools/mod_memory.py: every memory number (`python3 tools/mod_memory.py` prints them; none is copied into a doc).

## Before anything

- A new checkout is made ready by `scripts/install.sh YOUR_ROM.z64`: the packages, the decomp, the build and the
  play test, in one command (README.md, "Install").
- The mod's own code is in `src/`, which `scripts/setup.sh` copies into `decomp/`: edit it in `src/`.
- Edit the vanilla files inside `decomp/`, then save them into the patch with `tools/kit.py save-patch` before running
  anything else. Setup resets the vanilla files whenever the patch changes, refuses to reset edits that aren't saved,
  and drops them only with `--discard`. (docs/adding-things.md, "Before any of them")
- Run `scripts/check.sh` after every change; it must end with "All checks passed". IDO 7.1 is C89: declarations at the
  start of a block, no designated initialisers. What it compiles and enforces (the ROM layout, the rows and lines every
  thing needs, the kit-only calls, the patch's hooks, item ids, places, scenes, shops, sizes, quests, objects, models'
  layered faces, sounds, duplicate symbols, the play test's layout, the docs' section references and links) is listed
  there. (docs/how-it-works.md, "Checking changes without a ROM")
- Every new thing starts from its `tools/kit.py` command (`new-actor`, `new-module`, `new-item`, `new-text`... ;
  `slots` for the free actor slots), never by hand: it writes its line in every list and starts the code from
  `tools/templates/`, which keep the rules. A rule a template lacks goes into the template. (docs/adding-things.md,
  "Before any of them"; docs/how-it-works.md, "The scaffolding: tools/kit.py") A mod that keeps a player's manual
  (`docs/guide/`) files each thing's entry by the command's `--side` and `--manual`, and `check_manual.py` holds it to
  them; with no `docs/guide/` (the kit's start) there's none to keep. (docs/adding-things.md, "The player's manual")
- The mod's lists that grow are shown by `tools/kit.py list <what>`, read from the lists themselves, and what a room
  of the game's has by `tools/kit.py room`: never copy one into a doc. (docs/adding-things.md, "Adding things")
- The allow-lists in the checks only shrink: move a site onto the kit or the dispatcher, never add a line to get past a
  check. A budget is raised only on purpose. (docs/how-it-works.md, "Checking changes without a ROM")
- The trial build (`MOD_TRIAL=1`, `tools/kit.py trial`, `scripts/trial.sh`) is written into a checkout that's built and
  thrown away: never run it in one you commit from, and nothing of it goes into the mod's lists. (docs/adding-things.md,
  "Trying a scene in a real build")
- The play test (every CI build plays its ROM in an emulator):
  - The kit's route, `normal`, plays the plain game's start: the title screen, a new file, the opening, Clock Town's
    four parts and Termina Field. A mod's new thing gets a step of its own in `ROUTES`
    (`tools/playtest/route_parts/routes.py`).
  - Every step waits on the game's own state (read through `mm.Game` at `LAYOUT`'s offsets, never a number by hand)
    with a budget, never on a count of frames alone.
  - A known emulator issue is a named skip (`Step(..., skip="what, where seen")`), never a silent one.
    (docs/adding-things.md, "A step in the play test")
  - It publishes numbers and pass or fail only; frames only with the opt-in `play_test_frames`.
    (docs/github-build.md, "The play test")
- Only the patch is ever published. Nothing from the ROM goes into the repo but derived numbers as a line's fields.
  Never print `ROM_URL` (nor `OOT_ROM_URL`, `SM64_ROM_URL`) or ask for it in chat. (docs/github-build.md, "The
  secrets")
- Pieces of other games (Ocarina of Time, Super Mario 64) reach the game only through the fill: a hole in the mod's ROM,
  a committed program of derived numbers and the patcher (`tools/fillkit.py`) filling it from the player's own ROM;
  never a byte of theirs in the patch or the repo, and every use of a piece asks `ModForeign_Has` first. The kit has
  no pieces: `tools/kit.py new-foreign` makes one. (docs/how-it-works.md, "Pieces of other games: the fill")

## The kit's standing rules

- Every boss fight is begun with `MODBOSSFIGHT_HOLD_CLOCK | MODBOSSFIGHT_CONTINUE_HERE` and a `continuePos` on dry land
  where the fight starts, never `MODBOSSFIGHT_NO_SONGS`: the clock stops for every boss fight, a game over offers the
  continue choice, and the songs work. (docs/boss-kit.md, "The rules every boss keeps")
- No ability line is limited by default, and the time stop is never refused. (docs/how-it-works.md, "The boss fight's
  rules")
- A time stop wins against all bosses. Everything a boss does runs from its own update, so a time stop freezes it, and
  anything outside that checks `ModBoss_TimeStopped()`. (docs/boss-kit.md, "Time stop wins against all")
- No main code limit: the code segment's budget warns, never fails (its WARNING says how far over and what's at risk),
  and CI's memory route is the real test. Never quiet the warning by raising the line: make room, or measure again.
  (docs/how-it-works.md, "Memory")
- Frames stay off in CI: `play_test_frames` is ticked only when the mod's owner asks (they're pictures of the game made
  from the ROM).
- Players bring their own ROMs: the mod ships as a patch, and pieces of other games come only from the player's own
  ROMs, by the mod's patcher (its browser page the main path); CI's `OOT_ROM_URL` and `SM64_ROM_URL` are optional,
  their own job red without them while the build, patch and play test stay green. (docs/github-build.md, "The
  secrets")

## Code and memory

- Overlays can't call functions in other overlays. Shared state goes in the code segment (`src/code/z_mod_*.c`, listed
  in `spec/mod_code.inc`). (docs/how-it-works.md, "Memory")
- **Memory decides where code lives.** Every byte of the code segment, each file the ROM gains and Player's overlay
  come off the actors' memory in every scene. While `mod_memory.overlay_kits()` is true, a new kit an actor uses is an
  overlay kit (`src/kit/*.inc.c`, its functions static, included by each actor that uses it), and only registries and
  dispatcher rows go in the code segment, each raise of its budget on purpose; once a measurement reads `AMPLE` above
  the margin it turns false, and a kit several actors use may live in the code segment again. The numbers are
  `tools/mod_memory.py`'s, its `MEASURED` read in only with `--measured`, never by hand. (docs/how-it-works.md,
  "Memory"; docs/github-build.md, "Memory")
- A big model an actor draws only for part of its story is an object of the mod's own streamed in while it's drawn
  (`ModLook`, or `ModObjStream` for one plain buffer), never overlay data held for the actor's life; what's left of a
  boss after his fight is a small actor of its own. (docs/adding-things.md, "A model"; docs/how-it-works.md, "Memory")
- An object of the game's kept for the scene through room changes is `ModObject_RequestEx(..., MODOBJECT_PERSIST)`,
  never `Object_SpawnPersistent` at run time. (docs/adding-things.md, "An actor")
- A heavy new moment gets a scenario in the memory route (`MEMORY`), and a part that adds code measures again.
  (docs/adding-things.md, "A step in the play test")

## How the game reaches the mod

- The game calls the mod's modules only through the lifecycle dispatcher: a module is a row in `sModules`, never a new
  vanilla hook. Work that must hold still in a time stop goes in `frameWorld`, a hand-off to the next scene through
  `ModScene_Carry`, and a scene change is `ModScene_Go` or `_Redirect`, never `nextEntrance` by hand.
  (docs/how-it-works.md, "The lifecycle dispatcher")
- The mod's own lists live in mod-owned files that setup copies in and the vanilla files include, never in the patch;
  data the game reads a piece at a time goes in `src/static/`. (docs/how-it-works.md, "The ROM layout and the text
  table")
- The patch's added lines reach the mod only through `ModHooks_*` and the registry and kit queries. The game's calls
  that the kit wraps are made only in their kit piece (`check_kit_calls.py`'s table). No table of the game's is read by
  an item id that can be a mod item's without asking the item registry first. (docs/how-it-works.md, "Checking changes
  without a ROM")
- Generated files come from the scripts in `tools/`: edit the generator and re-run it, never the output. Generators
  share pieces only through `modelkit`, `scenekit`, `texkit`, `seqkit`, `fillkit` (the patcher's codecs and
  formats) and `binkit` (the scenes' binary backend), never by importing each other; a pouch item's icon and name are
  its item module's `item_textures()`, in the ROM only. (docs/how-it-works.md, "The generators")

## Link

- Whether Link is free to act is `ModLink_CanAct(play, needs)`, never a test of Player's flags (his face bare of the
  game's masks: `MOD_LINK_NO_MASK`, never `currentMask` read); Link let go of an actor is `ModLink_Forget`; bosses
  read him with `ModBoss_PlayerSituation`. (docs/how-it-works.md, "Whether Link can act")
- Moving him for a feature is `ModLink_RequestJump` (`_RequestJumpEx`; `_JumpOnA` for a held-A jump), `_ForceRun`,
  `_SpeedFloor`, `_SpeedScale`, `_AirVelocity`, `_FallLimit`, `_FallScale` (no fall damage), `_StompBounce`, `_Drive`,
  `_Put` (his feet put at a spot, asked every frame it's wanted), `_Settle` (out of a lock-on's walk or his guard into
  his stand, for a body's moves), or a dash through `ModLinkDash_Try` (`src/kit/mod_link_dash.inc.c`, under the
  caller's own `ModHold`), never Player's fields or the pad; a chain of enemies' next is `ModLinkChain_Next`
  (`src/kit/mod_link_chain.inc.c`; docs/how-it-works.md, "Enemy chains"), never a search of its own; what he lands
  on or bumps is `ModLink_Stomped`/`_Bumped`, and an actor that never counts has `MOD_ACTOR_NO_STOMP`. Something he
  comes down on that bounces him asks `ModLink_StompBounced` first and bounces him only when nothing else did, with
  `ModLink_StompBounceOff(play, actor, ModLink_JumpFor(...))`, never a speed by hand. (docs/how-it-works.md, "Link's
  movement requests")
- Holding him still is `ModHold_Begin` and `_End` (only ever the caller's own hold), `_Reserve` for a holder that comes
  later, `ModHold_Kind` to ask, `_Holds(play, by)` for whose it is, `_Pass(play, from, to)` to hand the caller's own on
  to an actor it spawned; never `Player_SetCsAction` by hand, never `gModHold.by` read. An animation hold let go in a
  time stop keeps the time stop (`gModHold.letGo`): a hold ends at once when `ModBoss_TimeStopped()`.
  (docs/how-it-works.md, "Holds on Link")
- Buttons and the A and B labels go through the input arbiter: an owner in `sOwners` calling `ModInput_Claim` each
  frame (a button Player reads as another, `ModInput_Remap`, asked each frame too), never `CONTROLLER1`.
  (docs/how-it-works.md, "The input arbiter")
- Anything on Link's limbs (a blade's look, a hat) is a line of `src/mod_wears.def`, asked every frame it's worn with
  `ModWear_On` from a `drawLink` row or an actor's Draw, begun at its press with `ModWear_Start`; never drawn by hand
  in Player's draw or his limb callbacks; an aura round a look is `ModWear_AuraPasses`, a look's being in asked with
  `ModWear_Ready`/`_Absent`. (docs/how-it-works.md, "Things on Link's limbs")
- A pose laid over an animation (bends of fifteen joints about the character's own axes) is the pose layer: Link's
  `ModPose_Link`, asked every frame it's wanted, an actor's `ModSkel_Pose` (`MODSKEL_POSE`); never his joint table or a
  limb callback by hand. (docs/how-it-works.md, "Poses: bends layered over an animation")
- Link drawn as another body is a line of `src/mod_bodies.def` (`tools/kit.py new-body`), made his with
  `ModBody_Become` and asked with `ModBody_Is`; what that body holds is a line of `src/mod_body_items.def`; never his
  skeleton, age properties, a segment of his draw or a list Player picked by hand. (docs/how-it-works.md, "Bodies on
  Link: the body kit"; docs/adding-things.md, "A body on Link") An OWN body's animation is asked through
  `gModBodyOwn` and streamed by `ModAnimStream` (`src/kit/mod_anim_stream.inc.c`) in its step, never by a moves file
  itself.

## Registries and saved state

- Actor traits: a feature that treats an actor specially asks `ModActor_Has`, never a list of ids; every `// Mod` actor
  has a row. (docs/how-it-works.md, "The actor traits table")
- Items: a pouch item is an append-only line of `src/mod_items.def`, its id `MOD_ITEM_ID_FIRST` (0xD0) plus its place,
  never one of the game's ids or a branch for it in a vanilla file; what a game person says to it is a
  `src/mod_reactions.def` line (docs/adding-things.md, "A pouch item"). It's given, taken, replaced and asked about with
  `ModItem_Give`, `_Take`, `_Replace` and `_Owned`, given before Link is let go. Its tick box on the patcher's page is
  its entry of `src/mod_pool.def` (`new-item` writes it); out of the pool it's never given, and whatever lies for Link
  asks `ModItem_ToGet`. (docs/how-it-works.md, "The item registry")
- Abilities: every item, power, form and ability has a line in the ability registry (its `MOD_CAN_*` flags and fight
  rule); bosses reason over the flags, never over item ids. (docs/adding-things.md, "An ability")
- Blades: every blade Link swings on B is an append-only line of `src/mod_blades.def`, started with `tools/kit.py
  new-blade`, given and asked with `ModBlade_Give`, `_Owned`, `_Chosen` and `ModBlade_InHand`; no file but the
  registry's names the game's swords. A blade's effects are the actor in its line's `fx` or `fxFlat` column (`new-actor
  --kind blade_fx`), reading swings and struck notes only through the swing kit (`src/kit/mod_blade_swing.inc.c`), never
  Player's weapon fields; a blade laid down is `ModBlade_Lay`/`_Unlay`, a stomp's answer `ModBlade_Stomp`'s, taken only
  by `ModBlade_TakeStomped`; a flat blade is mended only by its own blow on a `MOD_ACTOR_MENDS_BLADES` actor. A
  `TAKES_SPIN` line's actor says each update whether it takes the spin (`gModBlade.spinReady`, written only there) and
  hands the registry's hold on (`ModHold_Pass`) or lets it go; a line that hits harder than its source's gets a
  `MOD_SRC_*` of its own, and every weapon of the mod's is a case of `ModHit_Source`. (docs/how-it-works.md, "The blade
  registry, and the blade slot"; docs/adding-things.md, "A blade")
- Any actor drawn another shape is a `drawActor` row with `ModActor_ReshapeBegin` and `_End`, never the scale of an
  actor it hasn't taken (`ModActor_Take`); any actor drawn another colour is a `drawActor` row with
  `ModActor_ColourBegin` and `_End`. (docs/how-it-works.md, "The lifecycle dispatcher")
- Fight rules: every use of an ability asks them where it's used (`ModBoss_Allows`, `ModBoss_TryUse` on a press,
  `ModBoss_Spend`), never `ModBoss_FightOn()`; a boss changes a rule only for its own fight; a fight's adds are claimed;
  a cutscene that isn't a boss's own waits on `ModEvent_CanStartCutscene` (a boss's on `ModBoss_CanStartBossCutscene`).
  (docs/how-it-works.md, "The boss fight's rules")
- What a body refuses wherever Link is (an item, a mask, a vehicle) is its line's standing rules (`ModBossBodyRules`,
  `rules` column), asked first by `ModBoss_Allows`; never a test of `ModBody_Is` at the item, and no body refuses the
  time stop or the Song of Time. A mask is `MOD_IS_MASK` on its ability line (every game mask, every form but the
  human), never ORed in by code (`check_abilities.py`): one mask at a time is a body's refuse of it.
  (docs/how-it-works.md, "The boss fight's rules")
- Anything else that mustn't happen mid-fight asks `ModBoss_FightOn()` (or `ModBoss_FightOnBesides(ACTOR_X)`), never a
  flag of its own. (docs/how-it-works.md, "The boss fight")
- Saved state: a week event bit is a row of `tools/mod_flags.py`, never one by number or one the game uses (a pouch
  item's flag past them a `pouch` row, a bit of `modSave.pouchFlags`); new state goes in `SaveInfo.modSave` (new fields
  at the end, zero meaning "not yet"); changing how saved state is kept is a `MOD_SAVE_VERSION` migration in
  `ModSave_OnSaveRead`, never a cleanup. A place's state is a place flag. (docs/adding-things.md, "Saved state")
- A quest's step asked or moved on by a table (a condition, a talk's IF or FLAG) is a `ModFlag` of kind `MOD_FLAG_QUEST`
  (`MOD_QUEST_FLAG(quest, step)`), never a place flag of its own; a set of things seen in any order toward a step is
  place flags the person reads, the step itself still a `MOD_FLAG_QUEST`. (docs/adding-things.md, "A quest, and the
  journal")
- Developer tools: a line of `src/mod_dev.def`, asked with `ModDev_On`; never a debug flag of its own, and nothing
  changes while it's off. (docs/adding-things.md, "A developer tool")

## Sound, text and the HUD

- A song that replaces the scene's music is a music-arbiter owner calling `ModMusic_Want`, never the main music started
  or stopped by hand. (docs/how-it-works.md, "The music arbiter")
- A new song (docs/adding-things.md, "Music"); a sound effect, a line of `src/mod_sfx.def` (docs/adding-things.md, "A
  sound effect"); an instrument of the mod's own, never one of the game's (docs/adding-things.md, "An instrument of the
  mod's own").
- Text is `tools/kit.py new-text`'s, named by its define, each line within its box's width. (docs/adding-things.md,
  "Text")
- A HUD hint, meter or number is asked for every frame it shows, from Draw or a `drawHud` row (never Update), never
  drawn by hand; a hint's texture is in the ROM only. (docs/adding-things.md, "A HUD hint")
- A timer on the HUD is the game's own, lent by `ModTimer`, never `Interface_StartTimer`. (docs/adding-things.md, "A
  timer on the HUD")
- A title card is kept in the ROM only and shown with `ModBoss_ShowTitleEx` (a title that's a message, such as a Zelda
  maker project's, with `ModBoss_ShowTitleText`); nothing waits for it. (docs/adding-things.md, "A title card")

## Things to add

Each starts from its `tools/kit.py` command; its checklist and rules are its section of docs/adding-things.md.

- A vanilla room's actors or exits: a line of the scene additions table (`sPlaceLines`), never a patch edit or an
  actor's own scene test; Link landed at a spot that isn't a spawn is an exit's `MODPLACE_ARRIVE`. (adding-things.md, "A
  dungeon change")
- A puzzle or event: `--kind event` on the general names of `src/mod_event.h`, its cutscene on the side gate, its saved
  state a place flag. (adding-things.md, "A puzzle or event")
- An enemy: `--kind enemy` on `src/mod_enemy.h`, its death `ModEnemy_Die`, whether it stays dead a flag in its params.
  (adding-things.md, "An enemy")
- A person: `--kind npc`, talking through `ModTalk` (a talk it begins itself: `ModTalk_Call`). (adding-things.md, "A
  person") Its hours: a `ModSchedule` table. (adding-things.md, "A person with hours") A shop: the shop kit's lines,
  never the game's shelf shops. (adding-things.md, "A shopkeeper")
- What the mod says for a person of the game's is a row of the `onTalk` point, said by a voice: a reaction a line of
  `src/mod_reactions.def`, a whole talk first or instead a line of `src/mod_voices.def` (`kit.py new-voice`); never a
  line in the person's actor. A game person given a life of the mod's is a remake in its place (`new-actor --kind npc
  --remake ACTOR_X` and a REPLACE line). Whom Link talks to is `ModVoice_Person(player->talkActor)`.
  (adding-things.md, "A game person's talk"; "A game person remade")
- What a game person says by day, form or mask, in his remake, is his own line by name: a line of
  `src/mod_game_texts.def` (`kit.py new-game-text`), shown by a `MODTALK_TEXT_PICKED` line after `ModTalk_Pick`; never a
  game message by number. (adding-things.md, "A game person remade")
- An enemy of the game's that drops one of the mod's items is a DROP line of the scene additions table (`kit.py
  new-place drop`), what it drops a row of `En_Mod_Pickup`; never a branch in the enemy. (adding-things.md, "A drop from
  a game enemy")
- An actor of the game's a feature sends flying goes through the launch kit (`src/kit/mod_launch.inc.c`), taken under
  the feature's own holder and let go before any `Actor_Kill`; drops drawn to a point go through the pull kit
  (`src/kit/mod_pull.inc.c`), let go at the point for the drop's own update to collect. (docs/how-it-works.md, "Actors
  sent flying: the launch kit"; "Drops drawn to a point: the pull kit")
- A solid piece: a line of `src/mod_solids.def`, its collision put on only through `ModSolid_Attach`, never written by
  hand; an invisible wall is the collision-only `Screen` shape, never Link's position held by hand. (adding-things.md,
  "A solid piece")
- A new room: a scene of the mod's own, the scene generator's, reached by a `MODPLACE_WAY_BACK` door, its rooms meeting
  only at `scenekit` ways, walls back to back `LINK_PUSH` apart. (adding-things.md, "A new room")
- A model: imported from the mod's own files in `assets/models/<name>/`, never written by hand or copied from the ROM
  (one of Ocarina of Time's or Mario 64's is a piece read by its reader and filled by the patcher: adding-things.md,
  "A piece from another game"); a big or shared one is an object of the mod's own; an actor is `GAMEPLAY_KEEP` unless
  it names its object. A look lifted from the game's is its texture included from the decomp's build into an object of
  the mod's own, never its bytes (`check_objects.py`). (adding-things.md, "An imported model"; "A model")
- A detail on a surface (eyes, a mouth, a tattoo, a stain, a band, rust) is painted into its mesh with
  `modelkit.paint` (a band of one loft `split`, the face under a glued-on part left out), or, where painting costs too
  much memory, stands off it at least a twentieth of its size; never a layer a hair over it: the N64's depth buffer
  flickers one through the other, and `check_layers.py` refuses it. (adding-things.md, "A model")
- A character that moves its limbs: the game's `SkelAnime` on a skeleton written by `tools/animkit.py`, only the root
  moving. (adding-things.md, "A skeleton and its animations")
- An ocarina song: a line of `src/mod_songs.def`, never a change to the game's song table; whoever listens takes it with
  `ModNote_Song`. A song of the game's taken in one place is a line of `src/mod_game_songs.def` (`kit.py
  new-game-song`), heard with `ModNote_Hear`. (adding-things.md, "An ocarina song")
- A piece of another game: `tools/kit.py new-foreign`, a line of `src/mod_foreign.def`, drawn by an actor from
  `new-actor --foreign`; a step that needs it is `Step(..., needs=("oot",))` with its absent case. A piece reshaped as
  it's filled is a transform of `tools/fillkit.py` with its cases in `tools/test_fill.py`, and the mod's own data beside
  it (`new-foreign --model`), never a byte of it changed by hand. (adding-things.md, "A piece from another game")
- A scene of another game's: `tools/kit.py new-foreign --kind scene`, its rooms filled from the player's ROM and the
  rest a `scenekit.ForeignScene` description (named spawns and landmarks on floors read from the ROM, never a number
  by hand); an entrance into it without its pieces is the kit's way out (`MOD_FOREIGN_WAY_OUT`), never a test of its
  own. (adding-things.md, "A scene of another game's")
- A flashback: its director an event of the mod's in the remembered scene, alive only while `ModScene_InFlashback()`
  (the scene's story actors stand down then); Link's spot kept and given back by `ModPlace_MarkReturn` and
  `_GoReturn`, never the respawn data or `nextEntrance` by hand; what it taught given at home by the sender (a melody
  heard in it is `ModSong_Hum`, learned with `ModSong_Recall`), nothing saved in the remembered scene.
  (adding-things.md, "A flashback")
- A minigame (adding-things.md, "A minigame"), a quest (adding-things.md, "A quest, and the journal"), a code-segment
  module (adding-things.md, "A code-segment module").

## Bosses

- Every new boss, and every boss cutscene, is built on the boss kit (`src/mod_boss.h`, `src/code/z_mod_boss.c`; guide
  docs/boss-kit.md). A boss starts from the kit's template (`tools/templates/boss.c.in`), which the trial build's
  `Boss_Trial` is made from.
- Its rules (cutscenes, flashes, the health bar, the arena and playable area, the fight, strikes and grabs, Link in
  cutscenes, encounters, rooms, rewards, hits, attacks, the theme, rule changes and claims) are docs/boss-kit.md, "The
  rules every boss keeps".
- The kit's general pieces (`ModTrigger`, `ModRoom`, `ModStrike`, `ModHurt_Read`...) are what a boss uses, under the
  boss names of `src/mod_boss_names.h`. (docs/boss-kit.md, "The general pieces, and a boss's names for them")
- Start one with `tools/kit.py new-actor Boss_<Name> --kind boss`, or `--kind room_boss` for one fought in a room; don't
  copy kit code into a boss. (docs/boss-kit.md, "Building a new boss"; "A fight in a room")
- What a boss needs that the kit lacks goes into the kit and docs/boss-kit.md, placed by the memory rule.
  (docs/boss-kit.md, "Adding to the kit")
