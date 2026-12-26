# Adding things

> **From an earlier mod.** This page came with the kit from the mod it was first made for, and keeps its examples in
> plain words: where it speaks of the first, second or third boss, the Moon's fight, the companion, the charm, the
> truck, the flyer, the gathering, the march or the fire power, those were that mod's and aren't in this kit; the
> kit's pieces and the rules it shows are. ([CLAUDE.md](../CLAUDE.md) is the kit's own summary of the rules.)

To add anything (an actor, a boss, a module, an item, an ability, text, music, a model, a title card, a HUD hint, saved
state, and the rest below), follow its checklist here. One short checklist for each kind of thing the mod has: where it
starts (a `tools/kit.py` command, when there is one), what's left to do by hand, the rules that hold for it (a
thing's own rules have their home here; the rules of the mod-wide parts every thing meets, such as the dispatcher, the
input and music arbiters, holds on Link, `ModLink_CanAct`, the traits table, the item registry, the fight's rules and
memory, are their sections' in [how-it-works.md](how-it-works.md), each a "**The rules.**" block; a boss's are
[boss-kit.md](boss-kit.md)'s; [CLAUDE.md](../CLAUDE.md) points to each home), and
which part of `scripts/check.sh` fails when one of them is broken. After the checklists, [the mod-wide kit at a
glance](#the-mod-wide-kit-at-a-glance): everything a feature sits on, on one page.

Never copy one of the mod's lists that grow (the free actor slots, items and their ids, abilities, save flags and free
bits, text ids, input owners, modules, traits, songs, music owners, places, solids, scenes, objects, sound effects,
instruments, skeletons, quests, the game's lines by name, minigames, developer tools) into a doc, this one or any
other, nor what a room of the game's has. Ask the lists themselves, which read them from the lists' own files (and
`kit.py room` from your own ROM):

```bash
tools/kit.py slots            # the mod's actors, and the actor table's free slots
tools/kit.py list items       # the pouch's items, their ids and flags, and the next id
tools/kit.py list abilities   # the ability registry, and the MOD_CAN_* flags
tools/kit.py list blades      # the blade registry's lines: item, owner, flags, look, numbers
tools/kit.py list wears       # the wear kit's lines: look, and where each goes on each of Link's bodies
tools/kit.py list bodies      # the body kit's lines: each body's piece, look, form, size, home and rules
tools/kit.py list body-items  # the body-items kit's lines: each body's roots, lists, sheath, frames and blades
tools/kit.py list flags       # the save-flag registry, the free week event bits, the place flags, and SaveInfo.modSave
tools/kit.py list text        # the mod's messages and their defines, and the free text ids
tools/kit.py list owners      # the input arbiter's owners, by priority
tools/kit.py list modules     # the lifecycle dispatcher's modules, and the points each has
tools/kit.py list traits      # the actor traits, and the actors that have each
tools/kit.py list songs       # the mod's songs, and the sequence table's free slots
tools/kit.py list music       # the music arbiter's owners, by priority
tools/kit.py list places      # the scene additions table's lines
tools/kit.py list solids      # the solid pieces, and each shape's collision polygons and vertices
tools/kit.py list scenes      # the mod's own scenes, their ids, rooms, spawns and exits
tools/kit.py list objects     # the mod's own objects and their ids, and the imported models (made in Blender)
tools/kit.py list ocarina     # the mod's ocarina songs, their notes, flags and what each does, and the next id
tools/kit.py list quests      # the quest log's quests, and their nibbles of the save
tools/kit.py list game-texts  # the game persons' own lines the mod names (a remake's), their actors and ids
tools/kit.py list games       # the minigames, and their best scores' slots in the save
tools/kit.py list sfx         # the mod's own sound effects, and each bank's room in sequence 0
tools/kit.py list instruments # the mod's own soundfont's instruments
tools/kit.py list skeletons   # the skeletons (an armature's or a rig's): limbs, head, animations, their C names
tools/kit.py list devtools    # the developer kit's tools, their bits, names and boxes
tools/kit.py room SCENE_X     # what a scene's rooms have, from your own extracted ROM (numbers only; its paths too)
tools/kit.py room SCENE_X --flags  # the switch, chest and collectible flags its actors name, and the free ones
tools/kit.py list all
```

## Before any of them

- The mod's own code is in `src/` (and its lists in the mod's own files beside it), copied into `decomp/` by
  `scripts/setup.sh`: edit it there, never the copy inside `decomp/`.
- Changes to vanilla files of the decomp are made inside `decomp/`, then saved into the patch,
  `patches/0001-mod-hooks.patch`, with `tools/kit.py save-patch` (`git -C decomp diff > patches/0001-mod-hooks.patch`)
  before anything else runs: setup resets the vanilla files whenever the patch changes, refuses to reset edits that
  aren't saved (`--discard` drops them), and every `kit.py` command but `save-patch` refuses while there are any. So
  the decomp is set up (`scripts/setup.sh`) and has no unsaved edits before any of the commands below.
- A new actor, module, pouch item, ability line, blade, message, song, place line, solid piece, scene, imported model,
  sound effect or instrument (and the rest below that have one) starts from its `tools/kit.py` command (`new-actor`,
  `new-module`, `new-item`, `new-ability`, `new-blade`, `new-text`, `new-seq`, `new-place`, `new-solid`, `new-scene`,
  `new-model`, `new-sfx`, `new-instrument`...; `kit.py slots` lists the free actor slots), never by hand: it writes its
  line in every list (the actor table's line saved into the patch for you) and starts the code from
  `tools/templates/`, which keep the rules, each commented with the commit that paid for it. Keep those rules as it grows; a rule a template lacks
  goes into the template (check.sh compiles them).
- A command works everything out before it writes anything, prints what it wrote, then prints what's left to do by
  hand (repeated below). [how-it-works.md](how-it-works.md), "The scaffolding: tools/kit.py", has what each writes.
- Afterwards, `scripts/check.sh` (about five minutes). It must end with "All checks passed". What it compiles and
  enforces is [how-it-works.md](how-it-works.md), "Checking changes without a ROM". Then a CI build plays the ROM
  ([A step in the play test](#a-step-in-the-play-test)).
- Then the thing's section in [how-it-works.md](how-it-works.md) (how it works) and its lines in the README (what the
  player sees). The README states no rule. how-it-works.md holds the rules of each mod-wide part (its "**The
  rules.**" blocks: the dispatcher, the arbiters, holds, `ModLink_CanAct`, the movement requests, the traits table, the
  item registry, the boss fight and its rules, the giant, the generators, the ROM layout, memory and the checks), the
  homes [CLAUDE.md](../CLAUDE.md) points to; a checklist here that repeats one of them names that section, which is
  the rule's home, and a change goes there first. A thing's own rules are its checklist's here (a boss's
  [boss-kit.md](boss-kit.md)'s).
- And its entry in the player's manual, filed by the command's `--side` and `--manual` and written in the booklet's
  voice ([The player's manual](#the-players-manual)).

## The player's manual

The player's guide, docs/guide/, is an N64 instruction booklet and a strategy guide in one: the story and lore, every
item and power, how to do each side mission and secret, and a classic walkthrough, laid out round the mod's two parts,
the first part and the second part. By the user's standing word (2026-12-16) it's kept up to date with **every change
the player meets**, each fitted into the booklet's flow in its voice.

- **The flag.** Every command that makes something the player meets (`new-actor`, `new-item`, `new-quest`, `new-song`,
  `new-blade`, `new-devtool`, `new-joy-gift`, `new-squash-drop`, `new-scene`) files its entry, as a stub, where it
  belongs: `--side pre|post|both` (required: which part of the adventure it's in), `--manual PLACE` (`items`,
  `blades`, `songs`, `masks`, `main`, `missions`, `bosses`, `secrets` or `appendix`; each command has its default, a
  boss's `bosses`, a quest's `missions`...), `--manual-after HEADING` to put it right after the entry it follows in
  the story rather than at the end of its place, `--manual-title` for its heading, and `--walkthrough yes|no`
  (`--walkthrough-after HEADING`) for its step on the walkthrough's road (yes for `main`, `missions` and `bosses`).
  The places are `tools/manualkit.py`'s `PLACES`, each a slot marker in its chapter, its the first and second part sides
  in chapters 4 and 5. An actor the player never meets by itself (`prop`, `itemaction`, `solid`, `blade_fx`) says
  `--manual none`; nothing else may.
- **Anything else.** A change made without one of those commands (a feature of a module, a game person's new line, a
  secret) files its entry with `tools/kit.py manual --add feature "its name" --side ... --manual PLACE` (the same
  placing flags), or is written straight into the entry it changes. `tools/kit.py manual` prints the outline: each
  chapter's entries, their sides and the stubs left.
- **Write the stub** in the booklet's voice, then take out its `<!-- manual: todo -->` marker. A change to something
  already there changes its entry: one that changes the README changes a section whose sum the entry's readme marker
  holds, and the check fails until the entry says what the README now says and `tools/kit.py manual --stamp` is run.
- **The voice** is Nintendo's own N64 booklets and its official strategy guides, never a wiki's:
  - warm and excited, talking to the player ("you"), short sentences beside longer ones, an exclamation mark where
    Nintendo would put one; the story told in its own somber, italic voice;
  - the buttons as the booklets name them: the A Button, the B Button, C▲ C▼ C◀ C▶ (the C Buttons), +Control Pad ▲,
    the Control Stick, START, the R, L and Z Buttons; a place or item in CAPITALS where it's the point of a line;
  - ♦ for a list of facts, numbered steps for a mission, a table for a boss's moves (He does | You do), callouts as
    `> **TATL'S TIP:**`, `> **NOTE:**` and `> **WARNING:**`, the walkthrough's steps under **LINK'S OBJECTIVES**; each
    entry starts with its side (`` `PRE CHANGED` `` or `` `POST CHANGED` ``) and where it's found;
  - no machine tells: no "it isn't X, it's Y", no em dashes, few colons in running prose, no triplets for rhythm, no
    summing-up last lines. Read it aloud: it should sound like a 1998 booklet that loved its game;
  - facts from the README and the code, never guessed; never the Prelude of Light's notes (nor any song nobody
    teaches).
- **The booklet page.** `tools/booklet.py` builds the chapters into one page in the booklet's look (`scripts/build.sh`
  writes it into `out/patcher/`, beside the patcher). An entry's item or blade marker gives it its icon (the item's
  module's `icon_pixels()`); `<!-- manual: picture NAME -->` gives it a render of a model of the mod's own (its row in
  `PICTURES`: never a model with a texture lifted from the game, nor a piece of another game's); `<!-- manual: art
  NAME -->` draws the block after it as the page's own art. Nothing from a ROM is ever on it.
- `tools/check_manual.py` (in `scripts/check.sh`) fails on a thing of the lists or a README feature section without
  its entry, a changed section not stamped again, a stub not written, an entry without its side, a slot gone, a
  picture it doesn't know, a page that doesn't build, or a song's notes that mustn't be told.
- **Every commit.** On every push, CI's check (`tools/check_manual.py --commits`) holds each pushed commit that
  changes what the player can meet (`manualkit.PLAYER_PATHS`: `src/`, `assets/`, `patches/`, `spec/`, the models',
  sounds', items' and blades' generators, the README) to changing `docs/guide/` too. A commit the player meets nothing
  new in (a refactor, a fix nobody sees, a check) says so in a line of its message of its own: `Manual: <why>`. Merges
  are left alone; the commits they bring were held to it on their own line.

## An actor

`tools/kit.py new-actor <Prefix_Name> --kind prop|itemaction|npc|enemy|boss|room_boss|event [--traits T,...]
[--slot 0xNN] [--about "..."]` (a blade's effects' actor: `--kind blade_fx --blade <line>`, [A blade](#a-blade)). It takes the first free slot (`kit.py slots`), writes the actor table line (into the
patch), the overlay from `tools/templates/actor.c.in` for a prop or an item action (a boss: see the next section; a puzzle or an event: [its
own](#a-puzzle-or-event); an enemy: [its own](#an-enemy); a person: [its own](#a-person)), its traits row, a starting
size budget, and `spec/mod_overlays.inc` again. A prop, item action, person, enemy or boss starts on the skeleton kit
with a stand-in rig of its own ([A skeleton and its animations](#a-skeleton-and-its-animations)): `--skeleton <name>`
names another, `--plain` starts it without one. Its `--about` (as every command's) is a few plain words: it lands as it
is in C and in Python strings, so quotes, braces, backslashes, `*/` and line breaks are refused before anything is
written.

Left to do:

1. Make it what it is in `src/overlays/actors/ovl_<Name>/`. The template's rules are commented with the commits that
   paid for them; keep them.
2. Its model and title card from a generator (below); its text with `kit.py new-text`.
3. Check its traits row in `src/code/z_mod_actor.c` (`kit.py list traits` shows what each trait means and who has it).
4. Run `scripts/check.sh`, then set its budget in `tools/check_sizes.py` about 10% above the size it prints.
5. Spawn it from its story: a module's `onSceneStart`, or whatever summons it.

Rules (the actor's own):

- It can't call another overlay's functions: state two features share goes in the code segment (a module); a helper
  they share is an overlay kit (static functions in `src/kit/*.inc.c`, included by each) while `tools/mod_memory.py`'s
  `overlay_kits()` holds ([A code-segment module](#a-code-segment-module), step 4).
- Everything it does runs from its own update, so a time stop freezes it. Its Init is passive (it runs inside
  `Actor_Spawn`, even in stopped time and in the middle of another actor's update): it sets only this instance up,
  starts nothing (no cutscene, music, hold, claim or fight) and takes nothing global but a pointer to itself, which
  Destroy clears. Its Draw only draws. Anything it runs from elsewhere checks
  `ModBoss_TimeStopped()` ([boss-kit.md](boss-kit.md), "Time stop wins against all").
- Another actor is held still with `ModActor_Freeze(actor, frames)` (its freeze timer topped up, never by hand: The
  World, a spawn in stopped time; a hold it tops up every frame let go at once with `ModActor_Unfreeze(actor)`, the
  boss room's doorways'). A feature that takes one over and moves it itself (telekinesis's carry and throw, the Moon's
  Joy's followers, the march's children) takes it with the owned hold, `ModActor_Take(play, actor, owner, flags)`
  (`src/mod_actor.h`: one owner at a time, an owner of `ModActorHolder`; `MOD_ACTOR_TAKE_ROOMS` takes it along
  through the scene's rooms): `ModActor_Held(play, actor, owner)` every frame it moves it (held still, false once
  it's gone or let go), `ModActor_Holder` before taking one, `ModActor_Release` and `ModActor_ReleaseAll(play,
  owner)` in Destroy (its scale, tilt and room given back); a fight's claim and the NPC kills let go of it by
  themselves. A module's companion (what follows Link: the companion, the telekinesis cursor, a vehicle, a cutscene's
  director) is spawned with `ModActor_Spawn(..., MOD_SPAWN_ALL_ROOMS)` (a boss's `ModBoss_Spawn`), never
  `Actor_Spawn`, so a room change never takes it away (`tools/check_kit_calls.py`).
- A weapon of the mod's (a collider that strikes for Link: `AT_TYPE_PLAYER`, in its own files or an overlay kit it
  includes) is a case of `ModHit_Source` (`src/code/z_mod_boss_combat.c`) with its `MOD_SRC_*`, so a boss reads what
  hit it (`hurt.source`) and weighs it by its own rows, never by the blow's damage bits it borrows from the game's
  weapons (`tools/check_abilities.py`; a code-segment file that strikes is a line of its `CODE_STRIKERS`). The awakened
  Master Sword's effects actor is the example: its watcher's blows `MOD_SRC_MASTER_AWAKENED`, its ghost blades'
  `MOD_SRC_GHOST`.
- A vehicle is a line of the vehicle kit's registry (`sVehicles` in `z_mod_link.c`, `src/mod_vehicle.h`: its actor,
  its ability line, the item that calls it, the camera's raise at its seat, whether it flies) and gets Link in and out
  through it (`ModVehicle_Enter` / `_Leave`, or the overlay kit `src/kit/mod_vehicle.inc.c`'s `ModVehicle_Door`,
  `_GetIn`, `_GetOut`, `_Seat`, `_Controls`, `_LinkAnim`, `_FlyHeight`), taking an eject with `ModVehicle_TakeEject`;
  the camera's raise at the wheel is `ModAbility_SeatHeight`, the line's. Never a function pointer of Player's kept by
  a module, nor a flag of its own for "driving".
- The game's clock is held with `ModClock_Hold(MODCLOCK_BY_X)` and let go with `ModClock_Release` (`src/mod_timer.h`),
  never `Environment_StopTime` by hand.
- The effects an actor makes that the code segment doesn't need (a puff, a burst of motes, someone burning, its own
  sway and ripple: `ModFx_Steam`/`_SteamEx`, `ModFx_Motes`, `ModActor_Burn`) are the effects kit,
  `src/kit/mod_fx.inc.c`, which its C file includes; a flame, black smoke and the vanishing puff are the kit's
  (`ModFx_Fire`, `ModFx_Smoke`, `ModFx_Vanish`; a boss's `ModBoss_SpawnFire`, `ModBoss_Smoke`, `ModBoss_Vanish`). A
  sway or a quake of its own is the effects kit's `ModBoss_QuakeEx`, a distortion its `ModBoss_Distort` (both on a
  `ModBossSway`, ended with `ModBoss_SwayEnd` and in Destroy, the distortion alone with `ModBoss_DistortEnd`; the kit
  keeps each sway's quake at the game's own slot for it, so other quakes never push it out of a time stop's reach).
- The companion is sent away with `ModCompanion_Dismiss(play)`, never by hand.
- An object of the game's it draws without the scene loading it (a character, a creature) is streamed into a buffer
  of its own with `ModObjStream` (`src/mod_objstream.h`: `_Start`, `_Ready` polled each frame, `_Update` at the start
  of its update, `_Release` when it's let go, `_Destroy`), never a `DmaMgr_RequestAsync` of its own. One a player
  asks for and can be refused (a disguise's character) starts with `_StartIfRoom`, the kit's room check (the margin
  kept beside it, `MODOBJSTREAM_MARGIN`, tools/mod_memory.py's `MARGIN`): refused, the actor plays the error sound
  and nothing has begun (`noRoom` says why: `MODOBJSTREAM_NO_FIT`, no block holds the object, or
  `MODOBJSTREAM_NO_MARGIN`, one does but less than the margin would be left: an object that fits only by giving up
  the margin doesn't fit); never a test of the heap of its own. Looks it wants by phase, each with its skeleton, are
  the look kit's ([A model](#a-model), step 6). An object of the game's the scene lacks, kept for the scene through
  room changes, is `ModObject_RequestEx(play, id, MODOBJECT_PERSIST)` (asked again with each room's objects), never
  `Object_SpawnPersistent` at run time.
- Destroy ends what it started (camera, hold, theme, fight, sway, a taken actor) and clears every pointer to it.

What else it keeps, each at its home:

- Link: whether he's free, `ModLink_CanAct(play, needs)`, only the needs it means ([how-it-works.md](how-it-works.md),
  "Whether Link can act"); let go of an actor (frozen, gone: his lock-on, a talk it offered, an exchange, the
  ocarina's), `ModLink_Forget(play, actor)`, and his lock-on dropped whatever it's on (a power that takes his aim:
  telekinesis), `ModLink_DropLockOn(play)`, never Player's fields by hand; moved for a feature, Link's movement
  requests (`ModLink_RequestJump`, `_ForceRun`, `_SpeedFloor`, `_SpeedScale`, asked every frame they're wanted;
  `ModLink_OnFeet`, `_Airborne`: how-it-works.md, "Link's movement requests"), never his speed or the pad by hand; held, `ModHold_Begin`/`_End`
  (how-it-works.md, "Holds on Link").
- Buttons and the A and B labels: the input arbiter (an owner in `sOwners`, `ModInput_Claim`, `_Pressed`, `_Held`,
  `_Stick`: how-it-works.md, "The input arbiter").
- Another actor treated specially: `ModActor_Has(actor, MOD_ACTOR_*)`, never a list of ids (how-it-works.md, "The
  actor traits table").
- The kit's calls only through the kit: cutscene cameras, quakes, distortions, the screen's tint (`ModScreen_Tint`,
  asked every frame it's wanted), title cards, themes, `Player_SetCsAction`, colour filters on Link (`ModLink_Tint`,
  `_TintEnd` letting go of the caller's own) and on a frozen or dying actor (`ModActor_Tint`), even outside a boss;
  another colour on someone while something holds, `ModActor_ColourBegin`/`_End` from a `drawActor` row, never the
  game's filter or the fog's colour by hand (how-it-works.md, "Checking changes without a ROM": the kit-call lint).
- A scene change: `ModScene_Go(play, entrance, transIn, transOut, musicFade)` (`src/mod_scene.h`), or
  `ModScene_Redirect` for one the game has already started, never `nextEntrance` and `transitionTrigger` by hand;
  where a spawn of the scene is, `ModScene_SpawnPos` (how-it-works.md, "The lifecycle dispatcher").
- Music: the music arbiter ([Music](#music); how-it-works.md, "The music arbiter"); a sound that loops while something
  goes on, `ModSfx_PlayFor(sfx, frames)` ([A sound effect](#a-sound-effect)).

Caught by: the actor table check (`tools/check_mod.py`: an unset slot, the name, `ACTOR_` id, debug name and profile
agree), the traits table (`tools/check_actor_traits.py`: a row, in id order), the ROM layout (the overlay is in the
spec), the kit-call lint (`tools/check_kit_calls.py`), the size budget (`tools/check_sizes.py`), and GCC, IDO 7.1 and
the relocations.

## A boss

`tools/kit.py new-actor Boss_<Name> --kind boss --about "..."`: as an actor, from `tools/templates/boss.c.in`, a whole
small boss on the kit (a challenge on A, an intro on the fight beats and the cutscene director, `ModBossCs`, with the
camera's rigs and lens, its title card and theme, `ModBossFight`, an arena on a survey spot lit round from two places,
a storm, a stalk on `ModBossSteer` and a leap, attacks chosen from a table, each with a tell
and an opening: a stomp with a warning ring and a shockwave to jump, a swipe of burning claws as a timeline, a grab, a
roar that holds Link, and, angry, firebombs he can send back, burning ground and falling rocks; a body of parts with a
weak core, hits read by the kit into its health, phases and stuns, Link kept out of pits and the boss put back if it
falls, Tatl's hint and call-out and a taunt, the health bar with its name and phases, its own theme when angry, a
stand-in body on springing joints, a death in slow motion with a white flash, and a win with the fanfare that hands
everything back; it also starts when Link walks onto its ground, a `ModBossTrigger`, and keeps its story in
`ModBossSave`). Its traits row is `GATHER_IMMUNE, NO_STOMP` unless `--traits` says otherwise (the gathering leaves it
be; Link's stomps never count on it, and nothing squashes it), it gets an input owner for its
challenge, `MODINPUT_OWNER_BOSS_<NAME>`, priority 1, and two lines in the boss kit's tables
(`src/code/z_mod_boss_spawn.c`): its encounter (`sEncounters`, off) and its save line (`sBossSaves`, its stage kept for
the cycle), and its line in the seals' table (`src/mod_seals.def`, `MOD_SEAL_KIND_MOD`: the sealing scroll can seal
it, and its fight handles `MODBOSSFIGHT_SEALED`; check_seals.py).

Left to do: the actor's steps above, and

1. Check its challenge's priority against the other owners (`kit.py list owners`).
2. Where and when it appears: its encounter line, given its `when` (`MODBOSS_ENC_ON_ENTER`, `_NEAR`, `_SONG`...), its
   place (`MODBOSS_AT_FIXED`, `_GROUND`, `_LINK`, `_ACROSS`, or `_SPOT`, where its story left it with
   `ModBossSave_SetSpot`, the line still giving a place of its own for a visit with no spot: check_encounters.py) and
   its `ModBossCond` (scene first; `MODBOSSCOND_NOT_BEATEN` so a beaten boss stays gone for the cycle;
   `MODBOSSCOND_STAGE` for a line per stage of its story, as the first boss's), or a summoner of its own that spawns it
   with `ModBoss_Spawn`. A `_SONG` line is a summoner: it also brings the boss back on its rematch
   (`ModBossFight_TakeRematch`), as the second boss's does.
3. Its fight: [boss-kit.md](boss-kit.md), "Building a new boss", steps 2 to 10 (an arena spot from
   `tools/kit.py survey SCENE_X`, its tells and openings, its text, model, card, a theme from `kit.py new-seq --restore`, its
   reward).
4. A giant Link (the Giant's Mask works anywhere he fits: `src/mod_giant.h`): what your boss does about him, read from
   `ModBoss_PlayerSituation`'s `MODBOSS_LINK_GIANT` (the third boss's legs count a giant's blows double, his roar
   doesn't hold one), and whether a later phase refuses the mask (`ModBossRules_Change` from its update: the third boss
   himself does). The kit already copes (his body, the arena's margin, a cutscene's hold ending the giant, the gates
   waiting out his change).

A boss fought in a room of a dungeon or a building is `--kind room_boss` (`tools/templates/boss_room.c.in`): the same
lines but no input owner (it starts when Link walks in), and a small whole boss on the rooms pieces, `ModBossRoom` (the
walk-in, its doors sealed and the room's clear held, cleared the game's way when it's won), `ModBossMinions`,
`ModBoss_RequestObject`, `ModBossReward` (the heart container, the blue warp), `ModBoss_SpawnChest`, `_DropSpread`,
`_OfferItem`, the room's, its adds' and its rewards' functions the room kit, an overlay kit its C file includes after
`mod_boss.h` (`kit/mod_boss_room.inc.c`). Its encounter line is `MODBOSS_ENC_ON_ENTER` with `MODBOSSCOND_ROOM`; pick its chest flag from the scene's
free ones (`kit.py room SCENE_X --flags`). Its fight: [boss-kit.md](boss-kit.md), "A fight in a room".

Rules: every boss and every boss cutscene is on the boss kit, and its rules are [boss-kit.md](boss-kit.md)'s, "The rules
every boss keeps" (the cutscene director and its gates, flashes, a line mid-fight, the health bar, the arena and the
playable area, Link over pits, the ground, strikes and grabs, Link's turns, title cards, encounters and the story's
save, a fight in a room, aiming, hits read by the kit, attacks and tells, rewards, its adds claimed, the ability flags
over item ids, a time stop winning). Its fight is `ModBossFight_Begin`/`_Update`/`_End` (ended in Destroy too), always
with `MODBOSSFIGHT_HOLD_CLOCK | MODBOSSFIGHT_CONTINUE_HERE` and a `continuePos` on dry land where the fight starts
(`tools/kit.py room SCENE_X --at x,y,z` says whether a point is, and its floor's height), never `_NO_SONGS` (the user's
decision: the same place). What it needs that the kit lacks goes into the kit and [boss-kit.md](boss-kit.md), not into
the boss (an overlay kit unless it keeps state between actors: [boss-kit.md](boss-kit.md), "Adding to the kit"). The
first boss is the reference.

**Its summon line.** A boss with a line in the seals' table (`src/mod_seals.def`) has one in `src/mod_summons.def`
too, at the same place: how the summoning scroll's ally (`ovl_En_Mod_Summon`, one actor for every boss) draws and fights
as it, `MOD_SUMMON(seal, object, skeleton, limbs, idle, move, attack, scale, lift, reach, damage, flags, seg8)` (the
file's header says each). A boss of the game's is its own object, skeleton and animations by the decomp's XML names
(`scale` from `tools/kit.py object OBJECT_X <skeleton> --anim <idle> --scale S`, a size that fits beside Link; `seg8`
what its own Draw sets at segment 8). A boss of the mod's drawn from a rig whose object is too big (or too much of the
boss) builds its rig a second time (its description's `TARGETS`, `tools/import_model.py --target`: how-it-works.md,
"Imported models, and objects of the mod's own"), a line of `src/mod_objects.def` and its size budget, never a change
to how the boss draws. `new-actor --kind boss` (and `room_boss`) writes a new boss's line with its seal's, with no look
yet (`OBJECT_INVALID`, the rest `NULL` and 0): the summoning scroll refuses it with Tatl's line
(`MOD_SUMMON_TEXT_NO_LOOK`) until it's given one. Its limbs at most `EN_MOD_SUMMON_LIMB_MAX`. `z_mod_summon.c` and the ally's overlay don't compile
with a seal missing its line, a line out of order or a skeleton too big for the ally's tables.

Caught by: the actor's checks; the kit-call lint for anything done around the kit (and the gone fight flags); the
templates are compiled by check.sh too, so the starting point always builds.

## A code-segment module

`tools/kit.py new-module <name> [--about "..."]`: `src/code/z_mod_<name>.c` and `src/mod_<name>.h` from
`tools/templates/module.c.in`, its line in `spec/mod_code.inc`, and its row at the end of `sModules`
(`src/code/z_mod_hooks.c`), above the music arbiter's, which stays last (`scripts/check.sh` fails otherwise).

Left to do:

1. Write it. Its row runs after every other module but the music arbiter at each point: move it up if something must
   come first, and say why in the table's comment. Give it the points it needs (`src/mod_hooks.h`), a `MODHOOK_AT(point,
   function)` each in the points' order, and no entry for the rest (`kit.py list modules` shows who has which; the
   order and where each point is called from: [how-it-works.md](how-it-works.md), "The lifecycle dispatcher").
2. Its saved state: a field of `SaveInfo.modSave` by default, or a row of `tools/mod_flags.py` (below).
3. Run `scripts/check.sh` (the code segment's budget is `tools/check_sizes.py`'s `"code"`: past it a WARNING, not a
   failure, saying what's at risk; CI's memory route is the real test; never quiet the warning by raising the line),
   and describe it in [how-it-works.md](how-it-works.md).
4. Its bytes, `.bss` too, come off the actors' memory in every scene ([how-it-works.md](how-it-works.md), "Memory",
   has the rule and the numbers): while `tools/mod_memory.py`'s `overlay_kits()` is true (the last measurement under
   `AMPLE` above the margin: `python3 tools/mod_memory.py` says which holds, read from its `MEASURED`, never a number
   by hand), only a registry or a dispatcher row is a module; what an actor uses is an overlay kit (static functions in
   `src/kit/*.inc.c`, included by each actor that uses it), and each raise of the code budget is on purpose. The
   code-segment kits made while an earlier measurement had the rule relaxed stay as they are. A CI run or
   `scripts/measure.sh` measures again (`tools/mod_memory.py --measured`).

Rules (the dispatcher's, at their home in [how-it-works.md](how-it-works.md), "The lifecycle dispatcher"): the game
calls it only through the dispatcher, a row in `sModules`, never a new hook in a vanilla file. World work that must
hold still in stopped time goes in `frameWorld`; something handed to the next scene goes through the mailbox
(`ModScene_Carry`, or `ModScene_CarryValue` for a number with it), never a flag read every frame. If the game's own
code must ask it something, that's a query the hook check allows (a registry's or the kit's), not a `Mod<Feature>_*`
call in the patch.

Caught by: "every module has a row" and the ROM layout check (check.sh); the hook check (`tools/check_hooks.py`: the
patch names only `ModHooks_*`, `ModItem_*` and the registry and kit queries; its allow-list only shrinks); the size
budget.

## A pouch item

`tools/kit.py new-item <NAME> --fight allowed|limited|refused [--can F,...] [--forms all|human,deku,...] [--module m]
[--title "..."]`: `ITEM_MOD_<NAME>`, its line at the end of `src/mod_items.def` (so the next id: `kit.py list items`),
its pouch flag in the first free week event bit (once none is free, a saved pouch flag: `modSave.pouchFlags`, a
`pouch` row of `tools/mod_flags.py`), a stand-in icon and name in `tools/item_<name>.py` with its line in
`tools/gen_item_textures.py`'s `ITEMS`, and its C button's handler in its module (a new module named after it unless
`--module` names one).

Left to do:

1. Write its `use` handler, and check its line in `src/mod_items.def`: what it needs of Link to start and to stop
   (`MOD_LINK_*`: only the ones it means), where it works (`here`: NULL for anywhere, as the companion and telekinesis;
   otherwise only what physically or technically has to hold, each a kit test, never a list of scenes: room for a body
   it brings, `ModBoss_RoomForBody` with `MODBOSS_BODY_GROUNDED` for one on wheels or feet (`_LOW` for a vehicle the
   kit's seat keeps under the rooms' planes, `_KEEPS_ROOMS` for a body taller than the walls that keeps to their ways),
   and memory for its overlay, `ModBoss_RoomForActor`, as the truck's, the keys' and the third boss's head's are), how
   the press is taken (`press`), whether it's ever on (`isOn`), what having it means besides its flag (`given`), its
   ability flags and fight rule (asked by its press and greyed out on its C button where a fight refuses it: never
   `MOD_LINK_NO_FIGHT` in its needs). A heal or refill it gives goes through `ModBoss_Spend`, so a fight can limit it.
2. Draw its icon in `tools/item_<name>.py` (its item module, on texkit: an item with a model generator keeps its icon
   here too, never in the generator, which `gen_item_textures.py` doesn't import), then run
   `tools/gen_item_textures.py`.
3. Its tick box on the patcher's page: `new-item` writes its line at the end of `src/mod_pool.def` (its `--title`, or
   its name; `--pool-with ITEM_MOD_X` puts it in X's entry instead, for an item that's one thing to the player with
   another, as the companion with its shard). Out of the pool it's never given (`ModItem_Give` refuses it), so whatever
   lies for Link asks `ModItem_ToGet` ([how-it-works.md](how-it-works.md), "The item registry").
4. Give it with `ModItem_Give(play, ITEM_MOD_<NAME>)` from wherever Link gets it, before Link is let go from the
   cutscene that hands it over; its card, if any, is `ModBoss_ShowTitleEx`. Taken back (eaten, used up),
   `ModItem_Take`; turned into another, `ModItem_Replace` (the new one's `given` run, on the old one's C buttons);
   asked about, `ModItem_Owned`: never its pouch flag or `ModPouch_*` in new code ([how-it-works.md](how-it-works.md),
   "The item registry").
   Its box as it's held up is `MOD_<NAME>_TEXT_GOT`, one box from `new-item`: a second box that says how it's used
   is added by hand after a `BOX_BREAK` in `assets/text/mod_message_data.h`, each line within the box's width
   ([Text](#text); the charm's is the example), until `new-item` writes it.
5. Any button it takes besides its C button goes through the input arbiter. An item that claims every button while
   it's on (so Player never sees its C button) reads its own button with `ModItem_PressedOwn(play, ITEM_MOD_<NAME>)`
   every frame it's on, which runs its stop path as `ModItem_Press` would.
6. What a person of the game's says to it, if anything: a line of the reactions table, `src/mod_reactions.def` (its
   actor, the item, a save-flag row, the text, and how: `MODSAY_ENDS`, the talk ends there, or `MODSAY_THEN_THEIRS`,
   then the person's own talk; `| MODREACTION_WORN` for a line said only while the item is on). The item registry's
   onTalk row (`ModItem_OnTalk`) says it as Link takes the person's offer, through a voice
   ([A game person's talk](#a-game-persons-talk)): never a line in the person's own actor.

Rules: the mod's items are the item registry's lines, `src/mod_items.def` (`src/mod_item.h`, `src/code/z_mod_item.c`),
append only (a line's place is its pouch slot and id, saved on C buttons). A line holds its id (the only place it's
given), pouch flag, ability line, icon and name, its C button (`use`, how the press is taken, where it works, separate
start and stop needs), the forms it works in, and `given` (what having it means besides its flag). Its id is the mod's
own, `MOD_ITEM_ID_FIRST` (0xD0) plus its line's place (checked at compile time), past the end of every table the game
keeps by item id: never one of the game's ids, never an `ITEM_MOD_*` define elsewhere, a branch for one item in a
vanilla file, or an edit of `gPlayerFormItemRestrictions`. The game reaches them through `ModItem_*` (the C button is
`ModItem_Press`; its `Item_Give` hands the mod's own ids, `MOD_ITEM_ID_FIRST` to `_LAST`, to `ModItem_Give`), and
wherever it reads a table by an id that can be a mod item's (a C button's, the pause menu's) it asks the registry
first (`ModItem_Icon`, `ModItem_IsModItem`...: how-it-works.md, "Checking changes without a ROM",
`check_item_ids.py`). What a person of the game's says to one of the mod's items is a line of `src/mod_reactions.def`,
said through the onTalk rows (`tools/check_voices.py`), never a hunk of its own in the patch. Its icon and name are its
item module's `item_textures()`, in the ROM only (`mod_item_static`): nothing uses their symbols but for their
addresses. With no free week event bit left, `new-item`
stops: the pouch's flags have to move into `modSave` first (a migration: [Saved state](#saved-state)). A new item has
no place in a chest or a shop yet: [how-it-works.md](how-it-works.md), "The item registry", lists what a real
placement needs.

Caught by: the ability registry check (`tools/check_abilities.py`); the item id check (`tools/check_item_ids.py`: a
game table read by such an id without a registry guard); the compile-time checks in `z_mod_item.c` (ids unique and in
order, at most 32); the save-flag check; the generated-files check for its textures.

## An ability

Every item, power, form and transformation ability that changes what Link can do has a line in the ability
registry, `src/code/z_mod_ability.c`: what it can do (`MOD_CAN_*`, `MOD_IS_VEHICLE`, `MOD_HOLDS_LINK`...) and its
fight rule (allowed, limited within the fight's budget, or refused; a boss can change it for its own fight). A pouch
item's line is its line in `src/mod_items.def` (above). The rest start from
`tools/kit.py new-ability <kind> <NAME> --fight allowed|limited|refused [--can F,...] [--about "..."]`
(`kit.py list abilities` has the lines and the flags):

| Kind | Command | Left to do |
| --- | --- | --- |
| A power of the mod's | `new-ability power MOD_POWER_<X>` (also adds it to `ModPower` before `MOD_POWER_COUNT`) | Report it in `ModAbility_Active` (`z_mod_ability.c`) while Link is using it, so the kit sees its flags; ask its fight rule where it's used (`ModBoss_TryUse` on its press, `ModBoss_Allows` as it acts, `ModBoss_Spend` for what a heal or refill gives) |
| A mask worn as itself | `new-ability mask PLAYER_MASK_<X>` | Nothing more, unless the mod changes what it does |
| One of the game's items that changes a fight | `new-ability item ITEM_<X>` | Nothing more (a sword, a shield or milk needs no line) |

Then check its flags and fight rule. A line whose flags are data read at run time (a data-driven item's) is an asked
line: a row of the registry's `sAsks` whose function answers for it (how-it-works.md, "The boss fight's rules").

Rules: every item, power and ability is in the ability registry (`src/mod_ability.h`, `src/code/z_mod_ability.c`): new
pouch items (their line their line in `src/mod_items.def`, which the registry includes), new mask transformation
abilities, new `ModPower`s, the game's own items that change a fight, and Player's forms, each with one line saying what
it can do (`MOD_CAN_*`, `MOD_IS_VEHICLE`, `MOD_HOLDS_LINK`) and its fight rule (`MOD_FIGHT_ALLOWED`, `_LIMITED` within
the fight's budget, or `_REFUSED`), the kit's default for every fight. Bosses reason over the flags
(`ModAbility_Active(play) & MOD_CAN_FLY`), never over item ids, so every boss copes with it from the day it has its
line. A curse is a flag too: `MOD_SINKS` (Link sinks in deep water while it's on, the fire power's), which Player's
water check and `ModBoss_LinkCanSwim` ask, never a test of the power by name. Whether it can be used in a fight is asked
of the kit's fight rules where it's used (`ModBoss_Allows` as it acts, `ModBoss_TryUse` on a press, `ModBoss_Spend` for
what a heal or refill gives; a refused item greys out on its C button), never `ModBoss_FightOn()`, `MOD_LINK_NO_FIGHT`
or a flag of its own; no line is limited by default (the user's decision: heals stay unlimited for the first boss and
the second boss), a boss changes a rule only for its own fight, and nothing may refuse or cut short a time stop
([how-it-works.md](how-it-works.md), "The boss fight's rules"). A cutscene it starts waits on
`ModEvent_CanStartCutscene` (a boss's `ModBoss_CanStartSideCutscene`).

An ability that moves Link (a high jump, a bounce off what he lands on, a glide, a fall made harmless, a dash or a
blink) asks the movement requests (`ModLink_JumpOnA`, `_RequestJumpEx`, `_StompBounce`, `_AirVelocity`, `_FallLimit`,
`_FallScale`) or the dash kit (`ModLinkDash_Try`, `src/kit/mod_link_dash.inc.c`, under its own `ModHold`), after its
line's fight rule (`ModBoss_Allows`, `ModBoss_TryUse` on its press), never Player's fields (how-it-works.md, "Link's
movement requests", "Link's dash"). What it lands on or bumps is his contacts (`ModLink_Stomped`, `_Bumped`,
`ModLink_ContactCount`), never his place against an actor's.

If it changes Link's form, whom the game's people take him for is its form line's (`MOD_SEEN_AS_HUMAN`: the Fierce
Deity is met as Human Link), which every swept actor of the game's asks with `ModAbility_SeenForm`
(`src/mod_ability.h`); never another case for it in each of them. `tools/check_forms.py` (check.sh) finds a switch on
Link's form, or a table read by his form less one, with nothing for the Fierce Deity; anything else the game's actors
read is gone through by hand in the vanilla code that reads it.

A power with levels keeps one level: an upgrade is not a new ability, and what a level can do is a field of a table of
its levels, never a separate flag for it.

Caught by: the ability registry check (`tools/check_abilities.py`), for an item, a pouch item, a `ModPower` or a
form without a line, a line whose fight rule is asked nowhere, or a limited one that neither heals nor restores magic.

## A blade

A blade Link can swing on B (a katana, a Master Sword) starts from `tools/kit.py new-blade <name> [--two-handed]
[--src MOD_SRC_X] [--fight allowed|limited|refused] [--can F,...] [--title "..."] [--about "..."]`. It appends its
line to `src/mod_blades.def` (owned by its bit, offered in the blade slot, no look yet: the game draws its own blade),
writes its icon and name's module `tools/blade_<name>.py` from `tools/templates/blade.py.in`, adds it to
`tools/gen_item_textures.py`'s `BLADES` and runs it. Left to do:

1. Its numbers in its line: its size, reach (the Gilded Sword's 4000), damage (a blow's, a jump attack's or a spin's,
   a flat one's: 0 is the game's), what a stomp does to it (`FLATTENS`, `REFUSES`, or `AWAKENS` with its
   `awakensTo`), `NO_DULL` if the Razor Sword under it never dulls. Its fight rule and `MOD_CAN_*` flags are its
   ability line's (`MOD_ABILITY_BLADE`). Its hit source (`--src`): lines that share a source share their damage, so a
   line that hits harder than one of its source gets a source of its own (a `MOD_SRC_*` of `src/mod_boss_combat.h`, a
   blade's: `MODBOSS_SRC_IS_BLADE`), and each boss that weighs it gets its row (the awakened Master Sword's
   `MOD_SRC_MASTER_AWAKENED` beside the Master Sword's; [boss-kit.md](boss-kit.md), "The rules every boss keeps").
2. Its look: a wear ([Something on Link's limbs](#something-on-links-limbs)), named in its `look` column. A line that
   flattens names its flat look in its `flat` column: an object of the mod's own from a generator (`tools/kit.py
   new-model <name> --object --modelkit`, its `tools/gen_<name>_model.py` made in the sword hand limb's own units from
   the game sword's place there; [A model](#a-model)) and its own wear line, a `MODWEAR_STORY` look on his sword hand
   (`MODWEAR_ON_SWORD_HAND`), never the whole look squashed. Its effects, if any, are an actor of their own in its `fx`
   column (or `fxFlat`, its effects while it's flat), kept alive while it's in his hand: `tools/kit.py new-actor <Name>
   --kind blade_fx --blade <line> [--flat]` starts it from `tools/templates/blade_fx.c.in` (its going test, its place at
   his feet, the swing kit) and writes the column; one that takes a charged spin over has `TAKES_SPIN`, and its actor
   says every update whether it would take this one (`gModBlade.spinReady`, the fight's rule for its power asked there,
   `ModBoss_Allows`), then, the update after the registry took it and held Link for it, hands the hold on to an actor it
   spawned (`ModHold_Pass`) or lets him go (`ModHold_End`), never keeping it (how-it-works.md, "Enemy chains";
   `tools/check_blades.py` holds it to both). An enemy chain's next enemy is the chain kit's (`ModLinkChain_Next`,
   `src/kit/mod_link_chain.inc.c`). It reads Link's swings through the swing kit (`src/kit/mod_blade_swing.inc.c`: a
   swing begun, the blade's edge, whether it reaches an actor), never Player's weapon fields; what its blows broke from
   the struck notes (`ModBladeSwing_Struck`), never a hit flag off the actor. Drops it draws to Link go through the pull
   kit (`src/mod_pull.h`, the overlay kit `src/kit/mod_pull.inc.c`: taken under a holder of its own, never through
   anything solid, let go where the game's rule collects them), and a burst of sparkles is the effects kit's
   `ModFx_Burst`. What it sends flying goes through the launch kit (`src/mod_launch.h`, the overlay kit
   `src/kit/mod_launch.inc.c`: taken under a holder of its own, up into the sky, back at its sender or down to the
   ground, never what `ModLaunch_Refuses`, let go before any `Actor_Kill` and in its Destroy). Something Link comes down
   on bounces him (`ModLink_StompBounceOff` at `ModLink_JumpFor`'s speed) only when nothing else did
   (`ModLink_StompBounced`). How the two kits work: how-it-works.md, "Drops drawn to a point: the pull kit" and "Actors
   sent flying: the launch kit".
3. Its icon and name drawn in `tools/blade_<name>.py`, then `tools/gen_item_textures.py` run again.
4. `ModBlade_Give(MOD_BLADE_<NAME>)` from wherever Link gets it (and `ModBlade_Choose` to put it in his hand), before
   he's let go. Raised over his head as it's given, it goes through the give kit after `ModBlade_Give`: `item`
   `ITEM_NONE` (the kit gives only the mod's pouch items, so nothing twice) with `MODGIVE_OWN_LOOK`, the giver drawing
   it at `ModGive_HandsPos` while `ModGive_Lift` is above 0 (the give kit, `src/mod_give.h`; the Master
   Sword's arrival, `ovl_Obj_Master_Sword`, is the example).
5. Its lines in the README, and a step in the play test's trial route if it does something the others don't.

Laid on the blade rest and stomped there, it needs nothing more: the rest lays whatever B swings in his form
(`ModBlade_OnB`), lays it as `ModBlade_LaidLook` says (its look, flat or whole, or a game sword's get-item model) and
answers a stomp by its line's stomp column (`ModBlade_Stomp`). A new answer (a new `MOD_BLADE_STOMP_*`) is a show of
the rest's own (`ovl_Obj_Blade_Rest`'s `SHOW` state) and a step in `tools/playtest/route_parts/blade_rest.py`. How it
works: [how-it-works.md](how-it-works.md), "The blade registry, and the blade slot" (the blade rest).

Rules: a blade is a line of the blade registry, never a branch in Player or a second sword table; its lines are append
only (a line's place is its id, kept in `modSave.blade`, `bladeOwned` and `bladeFlat`), at most `MOD_BLADE_MAX`;
everything a line names is the code segment's, an object's or the ROM's (its icon and name in `mod_item_static`),
never an overlay's; what's in Link's hand is asked of the registry (`ModBlade_InHand`, `_Owned`, `_Chosen`), never
read from Player's sword fields or the game's sword ids, which only the registry's files name; a boss reasons over its
ability line and `MODBOSS_SRC_IS_BLADE`, never over blade ids; whether a fight allows it is its ability line's rule,
asked by the registry every frame (a refused blade isn't swung, the slot skips it). How it works:
[how-it-works.md](how-it-works.md), "The blade registry, and the blade slot".

Caught by: `tools/check_blades.py` (its line's columns, flags and numbers, a harder line sharing a hit source, append
only, its icon and name written by a blade module, the game's swords named only by the registry, its effects' actors a `blade_fx` template's: switch
category, the going test, never `TIME_STOP_EXEMPT`), `tools/check_kit_calls.py` (Player's weapon fields read
only by the swing kit and the registry), `tools/check_abilities.py` (its ability line),
`tools/check_item_ids.py` (the slot's pause ids read only by the registry).

## Something on Link's limbs

A thing drawn on Link (a blade's look, a hat, a charm, a marker) is a line of the wear kit, `src/mod_wears.def`:
copy a line (`tools/kit.py list wears` lists them) and give it its look (`MOD_WEAR`: an object of the mod's own,
streamed while it's worn; gameplay_keep's or the code segment's, `MODWEAR_NO_OBJECT`; or the wearer's own object,
`MODWEAR_HOLDER_OBJECT`; and its display list or draw function) and a place on each of his bodies that wears it
(`MOD_WEAR_AT`: the limb, `MODWEAR_FIST` or `MODWEAR_ON_SWORD_HAND`, its size along each axis in thousandths, its
place and turn on the limb). A display list in an object of the mod's own is named through that object's header:
add its `#include "objects/object_mod_<name>/object_mod_<name>.h"` to `src/code/z_mod_wear.c`, beside the others its
lines name. Then ask it every frame it's worn: `ModWear_On(play, MOD_WEAR_X, scale)` from your
module's `drawLink` row (`MODHOOK_AT(drawLink, ...)`, `tools/kit.py new-module`'s template says how), or from an
actor's Draw. A look Link puts on himself is begun with `ModWear_Start` at the press (false: no room, refuse the press
with the error sound); `ModWear_Keep` keeps a look streamed without drawing it.

Rules: what's on Link's limbs is asked every frame it's worn, never drawn by hand in Player's draw or his limb
callbacks, and a `drawLink` row only asks (it draws nothing, spawns nothing, changes no game state); an ask is by id,
so a line names nothing of an actor's overlay; a look that's an object of the mod's own is streamed by the kit (never
held for the scene), and a big one Link puts on himself keeps the actors' heap's margin (no `MODWEAR_STORY`). How it
works: [how-it-works.md](how-it-works.md), "Things on Link's limbs".

Caught by: `tools/check_hooks.py` (`LIMB_DRAWS`: drawing in Link's draw or a `drawLink` row), the play test's
`WEAR_HEAD` (an actor's ask gone once the actor is). The charm (`src/code/z_mod_charm.c`: a module's
`drawLink` row, its look begun at its press, kept streamed while it's worn, its object generated by
`tools/gen_charm_model.py` and checked against Link's lip by `tools/check_measured.py`) is the example of a look
Link puts on himself.

## A body on Link

Link drawn as another body (adult Link, Ocarina of Time's; Mario's later) is a line of the body kit,
`src/mod_bodies.def`. Its checklist:

1. Its piece: the other game's object packed for the body's segment (`tools/kit.py new-foreign <piece> --from oot
   --kind object ...`, its description's skeleton with `out_seg 0x0E`, its eyes and mouths and every root its hands
   need: "A piece from another game", below), filled by the patcher from the player's own ROM.
2. Its line: `tools/kit.py new-body <Name> --piece <piece> --wear-body MODWEAR_BODY_<X>` (`--kind limbs|own`,
   `--skeleton-form`, `--size N/D`, `--taller`, `--tunic R,G,B`, `--home SCENE_*|anywhere`, `--rules`) writes the
   line, its look's wear line (the piece's object, `MODWEAR_STORY | MODWEAR_BODY`), its places function (asking
   `ModForeign_Has` first) and its declaration, checked by `tools/check_bodies.py` before anything is written.
3. What it holds in place of the human's lists: lines of `src/mod_body_items.def` ("On another body", next), and
   every wear placed on the human given a place on the body's wear body (or named as not on it).
4. What it refuses wherever he is: its line's standing rules (`--rules`: a `ModBossBodyRules` in
   `src/code/z_mod_boss_rules.c`, ALLOWED or REFUSED lines over the ability registry's flags), asked first by
   `ModBoss_Allows`; a song the body can't play anywhere is a game-song line whose `when` is a body query
   (`new-game-song --when ModBody_IsAdult --tatl ...`: "An ocarina song").
5. Made his with `ModBody_Become(play, MODBODY_X)` from the story's own moment (a cutscene under a hold, waiting on
   `ModBody_Drawn` at most `MODBODY_LOOK_WAIT` frames), `ModBody_Can` asked before anything begins (the absent case);
   ended by the kit alone (a new cycle, a loaded file, a scene away from its home, a flashback, an absent piece).
6. Its steps in the play test: its absent case (`without=("oot",)`), refused away and at home where it must be, drawn
   whole, walked, through a mask and back, kept and ended (`route_parts/body.py`'s are the example), and its home
   with him in it measured in the memory route.
7. An own body (`--kind own --skeleton-form none --actor ACTOR_X`): its actor (`new-actor --kind prop`) sets
   `gModBody.own`, `.step` and `.move` in its Init and clears them in its Destroy; its draw places Player's body parts,
   focus, feet and hands as his limb callbacks would; its animation is a data piece streamed by `ModAnimStream`
   (`src/kit/mod_anim_stream.inc.c`) from its step, asked through `gModBodyOwn`. Mario's (`En_Mod_Mario`,
   `src/kit/mod_mario_draw.inc.c` and `_pick.inc.c`, `route_parts/mario_body.py`) is the example; its C file asserts its
   struct fits `MODBODY_OWN_INSTANCE` (the kit's room ask). Until its look is in, the kit draws nothing in his place
   (never Link's own body: `gModBody.hidden`); it asks its actor again each frame it isn't in and ends the body for room
   (`MODBODY_ENDED_ROOM`) at once when it can't come in, or after `MODBODY_LOOK_WAIT` draws of nothing; its item says so
   (the body mask's Tatl line, `MOD_MARIO_MASK_TEXT_NO_ROOM`). Its steps show each (`MARIO_LOOK_IN` the draws of
   nothing, `MARIO_ROOM_ENDS` the actor's end, `MARIO_LOOK_WAIT_ENDS` the look's). Its moves (`gModBody.move`) have him from a scene's first free frame (`MOD_LINK_NO_TEXT_BOX` in
   their needs, not `MOD_LINK_NO_TEXT`: the title card isn't a text box), and on every frame they let go to Player's own
   actions they still claim what the body can't do (an idle claim of A with no label taking the roll and the hops, B and
   R) and ask `ModLink_Settle` once he could be theirs again: nothing of the human's own (a roll, a hop, a slash, the
   shield) on any frame its body is shown. Its swords refused are a `MOD_POWER_BLADE` line in its rules. Mario's
   (`MarioMoves_LetGo`, `route_parts/mario_hands.py`'s steps watching every frame) is the example.

Rules: nothing but the body kit writes his skeleton, his age row, segment 0x0E of his draw or a list Player picked
(`tools/check_kit_calls.py`'s body rules), and the patch's calls of the body kit stay at their one place each
(`tools/check_hooks.py`'s `BODY_SITES`); his form stays the line's, so every item, mask, song and blade is the form's
as ever; no body refuses a time stop or the Song of Time. How it works: [how-it-works.md](how-it-works.md),
"Bodies on Link: the body kit".

Caught by: `tools/check_bodies.py` (every column, the places function, the rules), `tools/check_kit_calls.py`,
`tools/check_hooks.py`, and the body's play-test steps.

## On another body

What Link holds and carries while he's drawn as another body of the body kit's (`src/mod_bodies.def`: adult Link) is
the body-items kit's lines, `src/mod_body_items.def` (its header has each line's columns; `tools/kit.py list
body-items` lists them per body). For a new thing in his hands or on his back on such a body:

1. A root of the body's piece, by its name in the piece's header (`MOD_BODY_ROOT`: the piece's program in
   `tools/fills/` names it; never an offset, never a byte of the other game's).
2. The line that maps the list Player picks for the human to it: `MOD_BODY_LIST` (one of the game's tables and its
   index, a condition: the first line that matches wins), or for the sheath limb `MOD_BODY_SHEATH` (the shield on his
   back as Player has it, and what's in the sheath: none, the Master Sword, another sword).
3. A thing the game draws itself in a hand (a bottle's glass, a mask on his face, the bow's string) gets a frame round
   the game's draw at its site (`MOD_BODY_FRAME`: sizes in thousandths and a place in the limb's units), and a place
   the game reads in a hand (the nocked arrow, the hookshot's) a `MOD_BODY_VEC`.
4. A blade's look on the body is its `MOD_BODY_BLADE` line (a whole look, or `MOD_WEAR_NONE` where the list map's own
   hand is the look); a flat look is never a line (the registry draws it as ever); what the piece has no list for
   (the hookshot, his own swords' looks) is a wear with a `MOD_WEAR_AT` place on the body's wear body ("Something on
   Link's limbs", above), asked from the kit's `drawLink` row.
5. Render it offline (`tools/kit.py oot render --on`) and in game (a step's `r.look`, with `--frames` locally), and
   look at both; a step in the play test (`needs=("oot",)` for a piece of Ocarina of Time's) reads the map through
   `Game.body_items()` (the roots used, the frames drawn, how many lists were mapped) and `Game.wear()`.

Rules: a line names only a root, never a place in the piece (its offset is read by the kit after `ModForeign_Has`); a
body with no lines holds nothing of the human's (its skeleton's own lists); and the code behind the lines is the
kit's actor (`En_Mod_Body_Items`), alive only while Link is drawn as another body, so a new line costs the actors'
memory nothing in other scenes. How it works: [how-it-works.md](how-it-works.md), "On another body".

Caught by: `tools/check_body_items.py` (every column, a root the piece's header has, a site's kind, a blade line's
look, the readers' macros), `tools/check_foreign.py` (no place in a piece named in a line), the play test's adult
steps (`route_parts/adult_hands.py`) and their absent step without the pieces (nothing mapped, the kit's actor never
in).

## A move family

A body's moves used only in some places (Mario's swimming, his ledges and poles, his dives and slides) are a move
family: an overlay of their own, loaded only while one of its moves is needed, never code the body's actor carries
everywhere. Mario's three (`En_Mod_Mario_Swim`, `_Climb`, `_Slide`) are the example. Its checklist:

1. Its actor: `tools/kit.py new-actor En_Mod_Mario_<Name> --kind prop --plain`, the template's stand-in (its flame,
   collider and camera) left out, its C file including `global.h`, then `src/kit/mod_mario_family.inc.c` (Init, Destroy
   and Update: its step handed to the moves and taken back, gone by itself once unused, once he's not Mario, once his
   actor is gone), then its own kits (`src/kit/mod_mario_<name>.inc.c`, static). Its traits row: `NO_LIFT | NO_STOMP |
   NO_FREEZE` (everything it does runs from Link's frame, so a time stop never freezes it), and draws nothing.
2. Its id range: the family's actions are one range of `src/mod_mario_move.h`'s ids, named by
   `MOD_MARIO_FAMILY_OF(act)` and its own `MOD_MARIO_FAMILY_*`; its step is a `ModMarioFamilyStep` answering the next
   action, its numbers by pointer (its own table beside it, `sMarioPhys` handed in), the pure helpers from
   `src/kit/mod_mario_physfn.inc.c`, never `mod_mario_phys.inc.c` itself.
3. What calls it in stays in the body's actor (the core's glue, `src/kit/mod_mario_<name>.inc.c` included by
   `mod_mario_moves.inc.c`): a press, or a probe that passes only where its move begins (the trigger's whole test but
   the begin: a family brought in for nothing stays up its idle frames, and the next family asked for meanwhile is
   refused), which asks for it with `MarioMoves_Family`, then calls its step while his action is still the core's
   for the rest (its numbers as its move begins: the family's, answering the action begun, which the core sets); a family is spawned only after `ModBoss_RoomForActor`, one up at a time (kill, then spawn); refused, his move is the core's
   or Player's own (the fallback), counted in `roomRefused` and asked again after `MOD_MARIO_FAMILY_WAIT` frames.
4. Its fight rules asked where each move is used (`ModBoss_TryUse`, the body's power lines), as the core's are.
5. Its budget in `tools/check_sizes.py` about 10% over its built size, on purpose, and the moment it's heaviest in the
   memory route (`MEMORY`), with the family up: the worst moment pays the largest family, never the sum.
6. Its steps in the play test (`route_parts/mario_<name>.py`, their places in the routes part K's order): each move
   against the Sim's numbers, its fallback with the family refused (the developer kit's `MOD_DEV_MARIO_NO_FAMILY`), and
   its absent case (`without=("sm64",)`); a Sim layer of its own (`test_parts/mario_<name>_sim.py`, on `MemorySim`)
   that passes its steps and a broken one that fails each.

Rules: one family at a time; nothing of a family is saved (a cycle's reset finds none up); the family's actor is the
body actor's child and never outlives it. How it works: [how-it-works.md](how-it-works.md), "Bodies on Link: the body
kit" (the families) and "Mario's moves".

Caught by: `tools/check_sizes.py` (its budget), `tools/check_actor_traits.py` (its row), `tools/test_mario_moves.py`
(its table's rows against SM64's source), and its play-test steps.

## Text

`tools/kit.py new-text MOD_<FEATURE>_TEXT_<NAME> "box" ["box"...] --header src/mod_<feature>.h [--tatl] [--wrap [N]]
[--choices C1 C2 [C3] | --event | --tatl-hint] [--about "..."]`: the message at the first free id of 0x3E00-0x3EFF
(`kit.py list text`), at the end of `assets/text/mod_message_data.h`, and its define in the header. `\n` starts a
line, each argument is a box. `--choices`: a question, its two or three choices the last box's last lines (one line
each, in green, after `TWO_CHOICE` or `THREE_CHOICE` on a line of its own), the question in the lines left (a conversation's ASK line: [A
person](#a-person)); `--event`: the box ends waiting for its actor (`EVENT`: the game never closes it); `--tatl-hint`:
Tatl's C-up hint on an actor, `MOD_<FEATURE>_HINT_<NAME>` the next free hint id from 0x65, its message 0x1900 plus it
(0x1965 to 0x19FE). `--from 0xNNNN [--to 0xNNNN]`: the first free id at or above `--from` instead, refused when
`--to`'s band has none left: a part of a build that runs beside others takes its texts from its own band, so two
parts' ids never meet when they're joined (with `--tatl-hint`, a band of hint ids: `--from 0x86 --to 0x86`).

Left to do: show it (in a boss's cutscene `ModBossCs_Say` or a `TEXT`/`TATL` cue, which the clock waits for; a
cutscene of its own waits with `ModBoss_TextHolds`; a line mid-fight, `ModBoss_Say`, whose message is
`HEADER(0x0010, ...)` and ends in `FADE(n)`; elsewhere `Message_StartTextbox(play, MOD_<FEATURE>_TEXT_<NAME>, NULL)`),
and look at it in the game: a box is four lines, each no wider than the game's own widest line in its box (201 px in
the plain box, 194 in Tatl's, measured by the font's widths: `tools/textkit.py`), which new-text and check.sh hold it
to; `--wrap` breaks the lines at that width. Tatl's C-up hint (`--tatl-hint`) is set with `ModTatl_SetHint` (a boss's with `ModBoss_SetTatlHint`,
the same thing); `kit.py list text` shows the hints and the next free id.

A game person's own line, said by his remake, is named, never written: a line of `src/mod_game_texts.def`
(`tools/kit.py new-game-text`, [A game person remade](#a-game-person-remade)), its words the player's own ROM's.

Rules: text is in the mod's file, `assets/text/mod_message_data.h`, written by `new-text`, never the patch; the mod's
messages are 0x3E00-0x3EFF and Tatl's hints 0x1965-0x19FE, each id unique and named by its define, never by number; a
game message the mod shows is named by a line of `src/mod_game_texts.def`, never by number;
a box is four lines, each within its box's width; only the characters the game's font has (straight quotes, three
dots, no accents); a choice box's choices are its last lines, one line each.

Caught by: `tools/check_mod.py` (ids unique, every define naming a message and every message named, no id by number,
only the font's characters, a choice box's choices its last lines); `tools/check_game_text_ids.py` (no game message by
number in the mod's C, each game text's line its person's own); the "Messages" step encodes the text as the build
does.

## Music

`tools/kit.py new-seq <name> --restore|--no-restore [--title "..."]`: its composer `tools/gen_<name>_theme.py` from
`tools/templates/theme.py.in` (a stand-in tune on `tools/seqkit.py`), the `.seq` it writes, its `check_generated` line,
its line in `spec/mod_sequences.inc`, and its `DEFINE_SEQUENCE` line (`NA_BGM_<NAME>`) at the end of
`src/mod_sequence_table.h` (the mod's songs, which the game's sequence table includes after its own: append only, a
song's place is its id). `--restore` is for a boss theme that hands the music back. `kit.py list songs` has the mod's songs and
the free slots. A mod whose songs come with instruments of their own, filled from another game's ROM as it runs, has
empty rows for them at the end of the soundfont and sample bank tables: `src/mod_font_slots.h` (none in the kit;
MadMoonMaker's runtime adds some).

Left to do:

1. Compose it in its script (on `seqkit`: `song_layer` for its layers, `voice` for its channels, `triad`, `swell` for
   a note run backwards) and run it again; never a helper of its own that seqkit has.
2. A boss's theme: `ModBoss_PlayTheme(play, NA_BGM_<NAME>)` when its fight starts (or `ModBoss_Reveal`), and
   `ModBoss_EndThemeAuto(play, NA_BGM_<NAME>)` (or `ModBoss_WinFanfare`, `ModBoss_EndDefeat` when it's won) when it's
   over and in Destroy, with `ModBoss_RestoreMusic`. A hush before it, a phase's own theme and a faster last stand are
   the kit's too (`ModBoss_HushMusic`, `_ChangeTheme`, `_ThemeTempo`).
3. Any other song that replaces the scene's music (a place's, a feature's): the music arbiter's. An owner in
   `ModMusicOwner` (`src/mod_music.h`) and a line in `sOwners` (`src/code/z_mod_music.c`) with its priority and flags
   (`MODMUSIC_KEEP` to be put back if lost, `_HOLD_TIME` to keep the time of day off it, `_FROM_THE_TOP`);
   `ModMusic_Want(owner, NA_BGM_<NAME>)` from its module's `onSceneStart` and `frameInput` while it should play (a row
   above the `music` row), and `ModMusic_Play` on a cue of its own. Silence is wanted the same way
   (`ModMusic_WantSilence(owner)`); an owner with `MODMUSIC_FADE_ON_RELEASE` has its song faded out when it stops
   wanting it, `ModMusic_FadeOut` fades one by hand, and a fanfare is `ModMusic_Fanfare` / `_StopFanfare`. A boss
   that stops the scene's music for a while is `ModBoss_StopMusic` (put back by `ModBoss_RestoreMusic`). `kit.py list
   music` has the owners.

Rules: a new song is composed in its script on seqkit (`new-seq`), its `.seq` generated and its sequence table line
appended (append only: its place is its id), never edited by hand; themes start and end only through the kit (it also
holds off the scene's time-of-day music, and stops rather than hands back while the scene is taken down); any other song
on the main music goes through the music arbiter, never `SEQCMD_PLAY_SEQUENCE` on the main player or
`gSaveContext.forcedSeqId` by hand ([how-it-works.md](how-it-works.md), "The music arbiter").

Caught by: the generated-files check; the ROM layout (every `.seq` in the spec); the "Music" step assembles every
song; the kit-call lint (`Audio_PlayBgm_StorePrevBgm`, `Audio_RestorePrevBgm`, `SEQCMD_PLAY_SEQUENCE` on the main
music, `forcedSeqId`).

## A sound effect

`tools/kit.py new-sfx <name> --bank player|item|environment|enemy|system|voice [--importance 0xNN] [--about "..."]`:
its line in `src/mod_sfx.def` (`NA_SE_MOD_<NAME>`, its bank's next id after the game's) and its sound,
`tools/sfx/<name>.py` from `tools/templates/sfx.py.in` (two stand-in notes on the bank's font), written into sequence 0
by `tools/gen_sfx.py`. `kit.py list sfx` has the lines and each bank's room.

Left to do:

1. Make its sound in `tools/sfx/<name>.py` and run `tools/gen_sfx.py`: layers (two to four, by its bank) on the bank's
   font's instruments (`instrument=N`: `tools/kit.py font 0` or `font 1`, from your extracted ROM, lists each program
   with its samples, length and loop and the game's sounds that use it; without a ROM, the game's own sounds of the
   bank in `seq_0.prg.seq` show what each is) or effects (`effect=N`, numbered by `kit.py font`), or on the mod's own instruments (`instrument="NAME"`: a voice,
   [below](#an-instrument-of-the-mods-own)), then notes, rests, slides and repeats at 96 ticks a second. The longest
   layer is the sound's length.
2. Play it as any of the game's: `Actor_PlaySfx(&this->actor, NA_SE_MOD_<NAME>)` where an actor is,
   `Audio_PlaySfx(NA_SE_MOD_<NAME>)` for one with no place, `Actor_PlaySfx_Flagged(&this->actor, NA_SE_MOD_<NAME> -
   SFX_FLAG)` every frame for one that lasts while it's asked for.
3. Its line's importance against the bank's other sounds (the game's mostly 0x30, Link's and the system's higher:
   higher cuts them), distance, random pitch and flags.

Rules: a sound effect of the mod's own is a line of `src/mod_sfx.def`, append only within its bank (its place is its
id), its sound `tools/sfx/<name>.py` on `seqkit.Sound` written into sequence 0 by `tools/gen_sfx.py`, and it's played as
the game's are (`Actor_PlaySfx`, `Audio_PlaySfx`): never a channel written into sequence 0 or a line put in a bank table
by hand. Never play a sound that loops forever once with no actor's position and no stop (the game's own looping sounds,
`tools/check_sfx.py`'s `looping_sfx`): one that lasts while it's asked for is `Actor_PlaySfx_Flagged` every frame (step
2), and one held on while something lasts is `ModSfx_PlayFor(sfx, frames)` (`src/mod_music.h`, stopped at a scene change
and held in stopped time: [how-it-works.md](how-it-works.md), "The music arbiter"); the mod's sounds add at most
`seqkit.MOD_SFX_MAX` less the trial build's room to sequence 0 (every byte comes off the audio heap's sample DMA
buffers: raised only on purpose); it changes nothing its channel's next sound of the game's would find (the generator
sets only its layers); the game's own sounds aren't changed, only added to ([how-it-works.md](how-it-works.md), "Sound
effects and the mod's soundfont").

A block of lines that mirrors the game's own, for a body's voice: `tools/kit.py new-sfx-block <name> --bank voice
--like NA_SE_VO_LI_SWORD_N --count 32 [--map tools/sfx/<name>.py]` writes its 32 lines (`NA_SE_MOD_<NAME>`, `_01` to
`_1F`, each with its game line's importance and flags) from its map, `tools/sfx/<name>.py` (`SLOTS`: each of the
game's lines with its slot's sound, a name of `SOUNDS`, or `None`; without `--map`, a stand-in map from
`tools/templates/sfx_block.py.in`). A sound's first slot is its line; each later slot of it is `DEFINE_MOD_SFX_AS`
that line, and a silent one `DEFINE_MOD_SFX_AS` `MOD_SFX_SILENT`: a change of a slot's sound in the map changes those
lines' macros (check_sfx names each), never their ids. The body line's `voice` column is its first line
(`tools/kit.py new-body --voice`). Mario's is `tools/sfx/mario_voice.py`.

Caught by: the generated-files check (`mod_sfx.inc`); `tools/check_sfx.py` (a block's line not its map's, a block not
32 lines in a row of its bank or its slots not the game's from `LIKE`, a sound of `SOUNDS` no slot plays, a line
named for one of a block's sounds not its alias, an alias playing a line without a sound of its own; a line with no sound or a sound with no
line, an id not the same in C and sequence 0, an entry that isn't its channel, a bank past sequence 0's reach, an
instrument or effect its bank's font hasn't, sequence 0 without the mod's sounds not the game's, the sounds' bytes in
sequence 0 past `seqkit.MOD_SFX_MAX` less the trial build's kept room, C naming an id sequence 0 has no sound for:
the gap at the end of the enemy and voice banks); the kit-call lint (a looping sound played once with no position and
no stop); IDO (sfx.h's limits). The play test's stuck-sound watch fails a sound left on.
Play-tested: it plays where it's played, and the game's sounds of its bank still do around it (the trial's chime is
heard in every trial build: [A step in the play test](#a-step-in-the-play-test)).

## An instrument of the mod's own

`tools/kit.py new-instrument <name> [--wav FILE | --synth bell|pluck|tone|noise | --foreign LOW,NORMAL,HIGH
--ranges LO,HI | --foreign NORMAL] [--font mod|body] [--base-note C4] [--rate N] [--about "..."]`: its description,
`tools/instruments/<name>.py` from `tools/templates/instrument.py.in` (your
recording copied into `assets/audio/samples/Mod/`, or a stand-in sound seqkit writes), and `tools/gen_soundfont.py`
run: the font (`Soundfont_Mod`, index 0x29), its samples' bank (index 3), the generated samples, their lines in the ROM
layout and sequence 0's include of it. `--font body` puts it in the body's voice font instead (`Soundfont_ModBody`,
`SF42_<NAME>`: another game's samples only, a body's fuller voice, [how-it-works.md](how-it-works.md), "Sound effects
and the mod's soundfont"). `kit.py list instruments` has them.

Left to do:

1. Its sound: `sample()` on seqkit's `tone`, `bell`, `pluck`, `noise` (mono, -1.0 to 1.0), or `SAMPLE` a WAV of your
   own there (mono, 16-bit, at most 10 seconds); `BASE_NOTE` the note it sounds at its own rate, `LOOP` for one that's
   held (a recording's too: `new-instrument --wav` starts it as the WAV's own loop, its smpl chunk, and when they
   differ `gen_soundfont.py` writes the copy the build plays, `<name>.build.wav`, with `LOOP`'s), its envelope and
   release. Run `tools/gen_soundfont.py`. Or another game's samples (`--foreign`): three sample lines of
   `src/mod_foreign.def` (`tools/kit.py new-foreign --kind voice`), low, normal and high, key-ranged by `RANGES`, each
   sounding at its rate on its own note (`RANGES`' first, `BASE_NOTE`, `RANGES`' second); `gen_soundfont.py` writes
   their placeholders, zeros the patcher fills from the player's own ROM ([how-it-works.md](how-it-works.md), "Sound
   effects and the mod's soundfont"). Play one only on its own note: a note between two is the middle sample's.
2. Use it: a voice is a sound effect on it (`s.layer(instrument="<NAME>")` in a sound of `tools/sfx/`); a song names
   the font (`seqkit.sequence(..., fonts=(3, "Mod"))`, and every channel given the same `fonts=(3, "Mod")`, with
   `font="Mod"` and the instrument's name as its program for one on it: a channel that doesn't say plays the list's
   last font, so `sequence()` refuses it). In a sequence it's `SF41_<NAME>`.

Rules: an instrument of the mod's own is `tools/instruments/<name>.py` (`new-instrument`): a recording of yours (mono
16-bit WAV, at most 10 seconds) or a sample seqkit makes, never one of the game's, in the mod's soundfont
(`tools/gen_soundfont.py`); a voice is a sound effect on it, a song names it with seqkit's `fonts` (every channel
`fonts=(3, "Mod")`). The font is loaded with sequence 0 and stays in the audio heap's permanent pool, which has about a
kilobyte for it (`seqkit.MOD_FONT_MAX`, less `seqkit.TRIAL_FONT_ROOM` kept for the trial build's bell: about three
instruments), as the sounds' bytes in sequence 0 are held to `seqkit.MOD_SFX_MAX` less the trial's room ([A sound
effect](#a-sound-effect)); its samples are read from the ROM as they play. Never a sample of the game's (ROM data). A
sample generated is a generated file: changed in its description, never by hand.

Caught by: the generated-files check (each file `gen_soundfont.py --list` names); `tools/check_sfx.py` (a sample not
mono 16-bit or too long, a WAV no instrument has, sequence 0's fonts not the mod's first); check.sh's build of the font
with the decomp's tools (it must fit `MOD_FONT_MAX` less the trial's room, and the trial's copy the whole); the ROM layout (the font and bank in the spec). Play-tested: the
play test finds the font loaded in every trial build, and its instrument under the trial's chime.

## A model

A generator in `tools/`, `gen_<name>_model.py`, like `gen_first_model.py`: no command for one drawn from an actor's
overlay; one that's an object of the mod's own (step 6) starts from `tools/kit.py new-model <name> --object --modelkit
[--about "..."]`, which writes its generator from `tools/templates/object_model.py.in` (a stand-in shape on
`modelkit`, its `--object` and `--header`, tried first), its line in `src/mod_objects.def`, its files with their
`check_generated` lines, the ROM layout and a starting size budget: build the real shape in place of the stand-in
(`tools/gen_charm_model.py`, the charm's, is the example). A model made in Blender is imported instead: [An
imported model](#an-imported-model).

1. Build it on `tools/modelkit.py`: solids and smooth meshes, part lists, its setup display lists from `setup_dl`
   (`LIT_OPA`, `LIT_XLU`, `GLOW`...). A piece two models share goes in the kit, or in a parts module of its own
   (`tools/heli_body.py`); a generator never imports another.
   A detail on a surface (eyes, brows, a mouth, a tattoo, a stain, a seam, a strap, rust on a panel) is never a layer
   a hair over it: the N64's depth buffer can't tell the two apart, and one flickers through the other. Paint it into
   the mesh it's on with `modelkit.paint` (a flat-faced part's faces made a mesh first with `modelkit.flat`), make a
   band round a limb a colour band of its one loft (`modelkit.split`, a ring where the colour ends), and leave out the
   face under a part glued onto a surface (a layer of colour `None`): its painting, [The
   generators](how-it-works.md#the-generators); `tools/models/first_body.py` is the example. Painting cuts every
   triangle a detail crosses, so on a dense mesh it costs (a ribcage's every rib painted in made it three times the
   size, and a boss's model is memory at his fight's tightest moment): a detail may instead stay a shape of its own
   (`modelkit.strip_on`, a part) standing well off the surface, at least a twentieth of its size across, which
   `tools/check_layers.py` measures. Two parts that cross meet at an angle or stand well apart, never side by side a
   hair apart.
2. It writes one file, the path it's given (or its own `.inc.c` by default), starting "Generated by
   tools/<script>; edit that script instead of this file".
3. A `check_generated <script> <file>` line in `scripts/check.sh`.
4. Include the `.inc.c` in the actor's overlay (a model drawn from the code segment is an object of the mod's own,
   streamed in while it's drawn: the katana's, the moon's scar), and look at it with
   `tools/preview_model.py <file.inc.c> <out.png> <DL>`.
5. Something Link stands on or walks into needs the game's collision too: that's a solid piece's shape
   (`modelkit.collision`, in `tools/gen_solid_pieces.py`: see "A solid piece").
6. A big model, or one drawn only for part of an actor's story (a boss's look by phase), is an object of the mod's own
   (a generator's `--object`, or an imported one) streamed in only while it's drawn, never overlay data held in the
   actors' heap for the actor's whole life: the generator writes it with `--object <name>` and its header with
   `--header <name>` (each a `check_generated` line; its globals all `gMod<Name>...`, nothing in it but its own data),
   a line of `src/mod_objects.def` names it, `tools/import_model.py --spec` writes the ROM layout again (`new-model
   <name> --object --modelkit` does all of that), and the actor streams it in while it draws it, or asks the object
   space for it ([An imported model](#an-imported-model), step 5); a look on Link's limbs is a line of the wear kit,
   which streams it ([Something on Link's limbs](#something-on-links-limbs)).
   Looks it wants by phase, each with its skeleton, are the look kit's (`ModLook`, `src/mod_look.h`; the overlay kit
   `src/kit/mod_look.inc.c`, `#include "kit/mod_look.inc.c"`): its looks wanted by a mask, each skeleton set up once
   it's in; `ModLook_Init` from Init, `_Update(looks, n, want)` at the start of its update, `_Animate` after what it
   does, `_In` / `_Waited(looks, want, limit)` before a phase that shows them (a phase waits with `ModLook_Waited`),
   `_Anim`, `_DrawSkel` / `_DrawDL` from Draw, `_Destroy`; an actor with one look starts from `tools/kit.py new-actor
   ... --stream`. One plain buffer is `ModObjStream` itself (`src/mod_objstream.h`, segment 6 pointed at the buffer
   before each part). Never streams, ready bits or segment writes by hand. A module's own (what the code segment draws
   in a scene: the katana's, the moon's scar) keeps its `ModObjStream` in its own state, polls it from its row's
   `frameWorld` and forgets it with `ModObjStream_Forget` at its `onSceneStart`. The first boss's looks are the example
   (`tools/gen_first_model.py`, `BossFirst_UpdateLooks`).
7. A look lifted from the game's own (a texture of one of its objects, worn by a model of the mod's: the body mask
   wears the salesman's backpack mask) is included from the decomp's build of the user's ROM, exactly as the game's
   object includes it, into an array of the model's own name (`u64 gMod<Name>Tex[]` holding the one `#include
   "assets/objects/<object>/<texture>.inc.c"`), never its bytes in the repository, and only into an object of the
   mod's own (`src/objects/`): only a texture or look-up table the game's XMLs name. The ROM-less check compiles a
   zero-filled stand-in of its size (`tools/gen_stub_asset_headers.py`), and `tools/preview_model.py` resolves the
   include. `tools/gen_mario_mask_model.py` is the example.

Rules: generated files are never edited by hand: edit the script and run it again. Generators share pieces through
`tools/modelkit.py`, `tools/texkit.py` and `tools/seqkit.py`, never by importing each other.

Caught by: the generated-files check (the file matches its generator), "every generator writes only where it's told,
and every generated file is checked" (a generator writing elsewhere, a generated file or a generator without a
`check_generated` line), `tools/check_layers.py` (a face laid a hair over another of another colour, where it shows:
the display list, the two colours, the gap and where), `tools/check_objects.py`'s lifted-texture rule (a texture of
the game's included anywhere but an object of the mod's own, or anything but a texture the XMLs name), and the size
budget.

## An imported model

A model made in Blender (or anything that writes OBJ or glTF 2.0), imported into the game's own formats rather than
built from primitives in Python ([how-it-works.md](how-it-works.md), "Imported models, and objects of the mod's own").

1. Put its files in `assets/models/<name>/`: an OBJ with its MTL and PNG textures, a `.gltf` with its `.bin` and PNGs,
   or a `.glb`. They're your own work, never anything of the ROM's. `tools/modelio.py <file>` prints what a file has
   (its objects, materials, textures, triangles, skins and animations).
2. `tools/kit.py new-model <name> --from assets/models/<name>/<file> [--about "..."]` plus where it goes:
   - nothing more (or `--actor <Prefix_Name>` for an actor that's already there): **an actor's own model**, written
     into its overlay. `tools/kit.py new-actor <Prefix_Name> --kind prop --model <name>` (or `npc`, `enemy`,
     `itemaction`) makes an actor that draws it;
   - `--object`: **an object of the mod's own**, `OBJECT_MOD_<NAME>`, for a big model or one several actors share (its
     line in `src/mod_objects.def`, its file and header in `src/objects/object_mod_<name>/`, and a starting size budget,
     `"object_mod_<name>"` in `tools/check_sizes.py`: run `scripts/check.sh`, then set it about 10% above the size it
     prints). `tools/kit.py new-actor <Prefix_Name> --kind prop --object <name>` makes an actor that draws it, its
     profile naming the object; with `--stream` (a prop or item action, `--object` or `--skeleton` of an object) it
     stays `GAMEPLAY_KEEP` and streams the object into a buffer of its own while Link is near enough to see it
     (`tools/templates/stream.c.in`, on the look kit: `ModLook_Init` from Init, `ModLook_Update` first in its update,
     `ModLook_Animate` after, `ModLook_DrawDL` / `_DrawSkel` from Draw, its stand-in flame while it isn't in,
     `ModLook_Destroy`), so it can be spawned in any scene, whatever objects the scene loads;
   - `--solid`: **a solid piece's shape** (`tools/gen_solid_pieces.py`'s `SHAPES`); then `tools/kit.py new-solid
     <NAME> --shape <Shape> --does ...` and place it ([A solid piece](#a-solid-piece));
   - `--room`: **a room** of a scene of the mod's own: in its description, `model, collision = imported_room("<name>")`
     (from `modelkit`) and `Room(model=model, collision=collision + [its exit's floor])`, then `tools/kit.py
     scene-files mod_<x>` ([A new room](#a-new-room)).

   It writes the model's description, `tools/models/<name>.py` (what the file has, and a line for each of its
   materials), tries the import (a refusal stops it, saying which face, material or texture), and writes its files with
   their `check_generated` lines.
3. Look at the description: its `scale` (world units a unit of the file: 10, fast64's, by default, so Link is about 4.4
   units tall in Blender), its `axes` (`"z_up"` for a Z-up file), and each material's `ModelMaterial`: its texture's
   `format` (CI4, CI8, RGBA16, RGBA32, I4, I8, IA4, IA8, IA16; the importer's choice by default), `lit`, `alpha`
   (`"opaque"`, `"cutout"`, `"blend"`), `double_sided`, `colour`, `filter`, `wrap`, and for collision its `surface`.
   After a change there or to the file, run the importer again: `tools/import_model.py <name>` (and `--header <name>`
   for an object), `tools/gen_solid_pieces.py` for a shape, `tools/kit.py scene-files` for a room.
   For its size beside one of the game's characters, new-model prints how tall yours stands in world units, and
   `tools/kit.py object OBJECT_X [its skeleton] --anim <an animation> --scale <its actor's scale>` how tall the game's
   skeleton stands in that animation's first frame (`tools/objkit.py` posing it: `kit.py object OBJECT_COW gCowSkel
   --anim gCowChewAnim --scale 0.008` says 51.9); change `scale` until they agree. Its numbers are read from your ROM:
   never copy them into the repo but as a line's fields.
4. Its collision is the faces of its objects named `collision` (each material's name a surface preset: `stone`,
   `grass`, `wood`, `stone+hookable`... or its description's `surface`), never drawn; `collision="model"` makes its own
   faces the collision. An actor's or a piece's is at most 64 polygons.
5. An actor drawing an object comes only once the object's asked for: a room of the mod's naming it in its objects
   (`Room(objects=["OBJECT_MOD_<NAME>"])`), a place line (`tools/kit.py new-place add ... --actor ACTOR_<X>`: its
   object is its profile's, asked for by the kit), or whatever spawns it calling `ModObject_Request(play,
   OBJECT_MOD_<NAME>)` first and spawning it once `ModObject_Ready`.
6. Run `scripts/check.sh`, then try it in a real build (the trial's field has one of each: [Trying a scene in a real
   build](#trying-a-scene-in-a-real-build)) and look at it: its size and facing, its textures (not stretched, not
   upside down, see-through where they should be and nowhere else), its light, both sides of a double-sided face, its
   collision (walk into it and on it), and in a time stop.

Rules: a model made in Blender (or anything that writes OBJ or glTF) is imported, never written by hand or copied from
the ROM: its description `tools/models/<name>.py` (`modelkit.Model`), its C written by `tools/import_model.py` on
`tools/modelio.py` and `modelkit`'s imported models (`new-model <name> --from <file> [--object|--solid|--room]`, then
`new-actor ... --model <name>` or `--object <name>`). Its files are the user's own, in `assets/models/<name>/`, and
only the importer reads them (setup.sh doesn't copy
them into the decomp); every file a model names (its MTL, textures, a glTF's `.bin`) is inside its own folder (the
importer refuses one through `../` or an absolute path, which Blender writes for a texture outside the folder it
exported to: copy the texture beside the model first); its C is generated, never edited (edit the description or the
file, and import again). A texture fits one load of TMEM (4 KB, 2 KB with a palette), each side a power of two: split a
bigger one's faces into materials of their own. The N64 has vertex colours or lighting on a face, not both: the file's
vertex colours make a material unlit unless its description says `lit=True`. An actor draws an object of the mod's own one of two
ways. It names it in its profile, the one exception to "every actor of the mod's is `GAMEPLAY_KEEP`", and is killed
whenever it isn't loaded, so it's spawned only once the object's asked for (a full scene, 35 objects or the object
space's bytes, never loads it); or it stays `GAMEPLAY_KEEP` and streams the object into a buffer of its own with
`ModObjStream` while it draws it ([A model](#a-model), step 6: `ModLook`, or `ModObjStream` for one plain buffer,
segment 6 pointed at the buffer before each part). A big model, or one several actors share, is an object of the
mod's own: a line of `src/mod_objects.def` (append only: a line's place is its id, `OBJECT_MOD_<NAME>` from 0x283),
its file `src/objects/object_mod_<name>/` linked at segment 6 (`spec/mod_objects.inc`); its file may instead be a
generator's (`--object` and `--header`, each a `check_generated` line) in place of a description in `tools/models/`.
`tools/check_objects.py` checks them, `tools/kit.py list objects` shows them.

Caught by: the importer's refusals (a texture past TMEM or not a power of two, a vertex past s16, texture coordinates
past a face's 1024 texels, a JPEG, a collision material without a surface preset), the generated-files check (every
model's file is what its description makes of its file), `tools/check_objects.py` (the objects' list and files, every
description and what it goes into, each object's file data only and its own, linked on its own at segment 6, the
game's object table holding it at its id), `tools/test_models.py`, `tools/check_layers.py` (a detail laid a hair over
a surface: in Blender, model it into the surface's own faces, in a material or vertex colour of its own, never a decal
on top), the templates' check (an actor drawing an imported
model, one drawing an object, a solid shape and a room from a model), the ROM layout (an object's file in
`spec/mod_objects.inc`), and the size budget (an actor's own model is in its overlay).

## A skeleton and its animations

A character that moves its limbs, animated by the game's own `SkelAnime` on a skeleton and animations in the game's own
formats ([how-it-works.md](how-it-works.md), "Skeletons and animation"): made in Blender with an armature, or built in
Python as a rig. Every new character starts on it: `tools/kit.py new-actor --kind
prop|itemaction|npc|enemy|boss|room_boss` writes a stand-in rig of its own, `tools/models/<name>_body.py` (the wooden
puppet of `tools/templates/rig.py.in`, its Idle and Wave, at a size for its kind: a boss's about 100 units tall),
imports it into the overlay (`<name>_body_model.inc.c`, `<name>_body_model.h`, their two check lines) and animates it on
the skeleton kit, unless `--skeleton <name>` names one (a rig of your own, or a model made in Blender) or `--body` one
of the game's; `--plain` starts a character without a skeleton (the template's stand-in flame, or a `--model` or
`--object`). The companion (`tools/models/stand_body.py`) and the first boss (`tools/models/first_body.py`) are rigs of
their old generators' parts, their poses animations: the first boss is the worked example of a body with everything
below (two looks on one skeleton, springs, a layer of life and stride, his feet on the ground, props and points on his
limbs).

1. Make it:
   - **in Blender**: an armature with one root bone, the mesh bound to it with weights (each vertex goes to its
     strongest bone: shape a bend with edge loops) or parts parented to a bone (Ctrl+P > Bone), and its actions; only
     the root bone moves, the others only turn (no bone scaled, no shape keys); the materials opaque or cut-out. Export
     it as glTF (`.glb`) into `assets/models/<name>/`, then `tools/kit.py new-model <name> --from
     assets/models/<name>/<name>.glb [--object]`: a file with an armature is a skeleton (its description gets
     `skeleton=Skin(animations={...})`, each of the file's animations); one with animations but no armature is
     refused (if its parts are only parented to bones and the export has no skin, bind one of them with weights);
   - **or in Python**: `tools/kit.py new-model <name> --rig [--object]` writes `tools/models/<name>.py` from
     `tools/templates/rig.py.in`, a stand-in wooden puppet: its limbs (`r.limb(name, parent, pivot, parts)`, modelkit
     parts at its rest pose) and its animations (`r.animation(name, [Key(seconds, {limb: (x, y, z) degrees}, move=...)],
     loop)`). Make it your character. A part wrapped in `animkit.Unlit(...)` glows: drawn at its colour whatever the
     light (eyes that burn, a scar), still solid. A character of rigid parts each made in its own frame (a generator's
     joint-by-joint parts) is `r.part(name, parent, at, parts)`: its pivot its parent's plus `at`, its parts as they are
     about that pivot; a pose held is `r.pose(name, {limb: degrees})` (an animation of one frame, looping: the game's
     morph blends into it; `hold=2.0` holds it 2 s, its frame moving as the play test reads it, the same size), and
     `Rig.mirrored(pose)` the same pose the other way round (its `_l` limbs turned as its `_r` twins were, y and z the
     other way: the first boss's left-handed swipes and punch). `r.feet(limb, *points)` says what it stands on (its
     soles' heels and toes, its knee fronts, each in the limb's own frame): `tools/kit.py list skeletons` says how far
     each animation's first frame stands off the ground against standing straight (animkit's `stance`), the points its
     actor's `ModSkel_Lowest` puts it down on. A rig with looks (`Rig(looks={"asis": "first", "hell": "first_lower"})`,
     each limb's other looks' parts `looks={"hell": ...}`) is one skeleton and one set of animations in the actor's
     overlay, each look's limbs' lists in its object (the importer's `--look`, a generator's `look_c`): its actor draws
     whichever look's in with `ModLook_DrawLimbs` (a boss's phase changes its look, not its poses). A description in
     units of its own (an old generator's) says `Model(scale=..., units=...)`: its vertices are `scale x units` of its
     numbers, its header's `<PFX>_SCALE` `1 / units` (the companion's: 0.0105, units 1 / 0.0105). Limbs of the same
     faces in their own frames (a pair of arms) share one display list, each drawn at its own matrix (the companion's
     legs and arms). The third boss's colossus and the third boss himself (`tools/models/third_colossus.py`,
     `third_human.py`, on the parts module `tools/third_body.py`) are rigs of this kind, their keys put down on the
     ground at every frame by `third_body.settle` (no root height typed by hand).

   `--object` makes it an object of the mod's own (a character's set of animations belongs there: each animation is
   about (limbs + 1) x 3 x frames x 2 bytes for its channels that move); without, it's an actor's own.
2. In the description, mark each animation looping (`Anim(loop=True)`: its last moment is its first again) or played
   once (`Anim(loop=False)`); the first is the actor's at the start. `head=` names the limb that turns toward Link (one
   called head otherwise). After a change, `tools/import_model.py <name>` and `--header <name>` write its files again.
3. `tools/kit.py new-actor <Prefix_Name> --kind prop --skeleton <name>` (or `itemaction`, `npc`, `enemy`, `boss`,
   `room_boss`; without `--skeleton`, a stand-in rig of its own as above): an actor
   whose struct keeps a `ModSkel` right after its `Actor` and its joint and morph tables (`<PFX>_LIMB_MAX`), on the
   skeleton kit (`#include "kit/mod_anim.inc.c"`, `src/mod_anim.h`): `ModSkel_Init` in Init, `ModSkel_Update` in its
   update, `ModSkel_Draw` in Draw (`ModSkel_DrawEx` to draw it somewhere of its own, or to note its limbs' points as
   it's drawn with a post-limb callback: never `SkelAnime_DrawFlexOpa` by hand). Its Idle loops its first animation and plays its second every few seconds: make it
   what the character does, with `ModAnim_Play(&this->skel.skelAnime, &<Anim>, loop, morph)` and
   `ModAnim_Done(&this->skel.skelAnime)` (or the game's `Animation_Change`, `Animation_OnFrame`;
   `ModAnim_At(&this->skel.skelAnime, &<Anim>, frame)` for the moment a frame comes: a blow, a footstep). A character
   that changes poses asks for one a frame, once it's decided, from its update (two plays in a frame start the blend
   again: the companion's `poseId` is set by its moves and played once, after them). The boss, room boss and enemy
   templates play their first animation and their second in an attack (the boss's swipe, the enemy's bite), held still
   while stunned or frozen, and draw it shrinking away as they die (`ModSkel_DrawEx` at the death's fade); the person's
   turns its head toward Link through the kit (its eyes `<NAME>_EYES_HEIGHT` up, its focus). More from the kit, each
   compiled only into an actor that asks for it before it includes the kit (an overlay pays for every byte):
   - `#define MODSKEL_FADE`: `ModSkel_DrawFade(skel, actor, play, alpha)` and `ModSkel_DrawFadeEx(..., &pos, yaw,
     scale, alpha, postLimb)` draw a skeleton that fades as a whole (`Rig(fade=True)` or `Skin(fade=True)`: every
     material see-through, its alpha the environment colour's) with the see-through faces: a ghost, a spirit (the
     Stand). Its parts are drawn in their order (see-through, the later over the earlier), not a material at a time.
   - `#define MODSKEL_TURNS`: `ModSkel_Turns(skel, turns, count)` from Init, a `ModSkelTurn` table in its struct (each
     its limb and a turn its update writes), each added to its limb's animated turn as it's drawn: a limb turned from
     code (the companion's clock hands, a gun aimed at Link), or a whole layer over the animation, a turn for every limb
     (the first boss's breath, twitches and stride). `ModSkel_Move(skel, &move)` from Init: its root's place moved by a
     `Vec3f` its update writes (a body put down on its feet, a bob, a seat).
   - `#define MODSKEL_SMOOTH`: an eased blend in place of the game's linear morph (the companion's, its old pose table's
     ease): `ModAnim_Play(..., 0)`, then
     `ModSkel_Smooth(skel, rate)` after `ModSkel_Update` (`rate` of the way a frame, ending on the animation's pose);
     `ModSkel_SmoothSnap` from Init.
   - `#define MODSKEL_SPRING`: each limb springing after its animation with follow-through (`ModSkel_Spring(skel,
     springs, rate, lag, damping)` after `ModSkel_Update`, a `ModSkelSpring` a limb in its struct, `lag` and `damping`
     0 to 100 a limb), a blow's jolt `ModSkel_Kick(springs, limb, x, y, z)` springing back by itself, and
     `ModSkel_SpringSnap` from Init or a pose snapped to (the first boss's body; the boss template's on a skeleton).
   - `#define MODSKEL_FEET`: `ModSkel_Lowest(skel, points, n, add)` from the update: the lowest of its `ModSkelPoint`s
     under this frame's pose (plus a layer's turns, `add`), what it's put down on the ground by through `ModSkel_Move`
     (the first boss's ground rule), never a pose's legs worked out by hand.
   - `#define MODSKEL_POINTS`: from its post-limb callback (`ModSkel_DrawEx`'s `postLimb`), `ModSkel_Points(limbIndex,
     points, n, out)` notes points on a limb as it's drawn (its eyes, a claw's tip: where its blows come from) and
     `ModSkel_DrawOnLimb(play, dl)` draws what it holds at the limb's matrix (a gun, a can); `ModSkel_PointsNow(skel,
     &pos, yaw, scale, points, n, out)` notes them from the update instead, this frame's pose with its turns (hitboxes
     that mustn't be a frame late: the second boss's blades).
   - `#define MODSKEL_HIDE`: `ModSkel_Hide(limbs)` around a draw leaves out the limbs of a mask (`MODSKEL_LIMB(limb)`),
     each still placed for its children (a prop put away: the second boss's mouth katana). `ModSkel_Hide(0)` after. A
     skeleton of more than 31 limbs hides with `ModSkel_HideEx(limbs, high)`, `high` a mask of the limbs from 32 on
     (`MODSKEL_LIMB_HIGH(limb)`: the Ossuary King's chains, crown and ribs' souls), `ModSkel_HideEx(0, 0)` after; a
     limb past 31 is never put in `ModSkel_Hide`'s mask, where its bit would be another limb's.
   - `#define MODSKEL_KEPT`: `ModSkel_DrawKept(skel, actor, play, joints,
     &pos, yaw, scale)` draws a joint table kept from another frame on the see-through display list, its colours and
     alpha set first (afterimages: the second boss's phase 2).
   A rig of rigid parts in plain colours (`Rig(colours_only=True)`) sets each part's colour as a primitive colour
     with no material list (the setup's combiner its draw's: the second boss's `sSecondOpaSetupDL`).
   - `#define MODSKEL_LOOKS` (with the look kit, `src/kit/mod_look.inc.c`): `ModLook_DrawLimbs(look, play, actor,
     skel, dls, &pos, yaw, scale, postLimb)` draws a rig with looks' one skeleton with that look's lists swapped in
     (`<prefix>LookDLs[<PFX>_LOOK_...]`, segment 6 at its buffer), and `ModLook_DrawFade` (with `MODSKEL_FADE`) a
     streamed look's own fading skeleton.
4. Place it (a place line, or a room's places; an object's actor only once its object's asked for, as an imported
   model's), run `scripts/check.sh`, and try it in a real build: its size and facing, every animation, the bends (no
   cracks where limbs meet), its head turning to you, the switch between animations (blended, no jump), and under The
   World (it stops dead, mid-move).

**A body of the game's own** (a cow, a dog, a soldier: a skeleton of the game's, named by symbol, nothing of it in the
repo) is `tools/kit.py new-actor <Prefix_Name> --kind prop --body OBJECT_X:gXSkel:gXAnim[:gXAnim2] [--scale S]` (or
`itemaction`), on the same template and skeleton kit: its header defines `<UPPER>_BODY_LIMB_MAX` (the
object's header's) and `<UPPER>_BODY_SCALE`, its profile names `OBJECT_X` (so it comes only once its object's in the
room, as an object of the mod's own: `tools/kit.py object OBJECT_X --scene SCENE_X` says what it costs of that scene's
object space), and its Draw is `ModSkel_DrawSetup` with the setup display list the object's vanilla actor's Draw uses
(read from the decomp's source: `Gfx_SetupDL37_Opa` for the cow). `tools/kit.py object OBJECT_X` lists the object's
skeletons and animations and how tall each stands. Only a self-contained Flex skeleton of standard limbs: new-actor
refuses one of another kind, and, with your ROM, one whose display lists read segments its vanilla actor sets (eyes
and mouths at 8 and 9, render modes at 0xC: about half of them), naming the actors that set them, since that's draw
code of its own, written by hand as the disguise's are. Its head doesn't turn (a game skeleton's head limb has its own
axes), and a person on a body waits for the first one's look in a real build. The trial's cow (`Obj_Trial_Body`, in
the Trial Field) is one.

Rules: a character that moves its limbs is animated by the game's own `SkelAnime` on a skeleton and animations in the
game's formats, written by `tools/animkit.py` (through `tools/import_model.py`) from a glTF's armature
(`skeleton=Skin(...)`) or a rig built in Python (`skeleton=Rig()`), never hand-typed poses for a new character nor
animation data by hand. Every new character starts on it: `new-actor` of a prop, item action, person, enemy or boss
writes a rig of its own unless `--skeleton`/`--body` names one, a plain model only with `--plain`; rigid parts are
`rig.part`, held poses `rig.pose`, a limb turned from code `ModSkel_Turns`. Its actor is on the skeleton kit
(`src/mod_anim.h`, the overlay kit `src/kit/mod_anim.inc.c`), its `ModSkel` right after its `Actor` and its joint
tables in its struct. Only the root moves and no limb scales (the game's limbs only turn: the kit refuses an
animation that does, naming the bone); one matrix a vertex; nothing see-through
but a skeleton that fades as a whole (`fade=True`, drawn with `ModSkel_DrawFade`);
at most 254 limbs; the animation moved only from the actor's update (a time stop freezes it with it) and only drawing in
Draw; a limb callback never skips a limb (the matrices after it would go out of step); its files are generated (edit
the description or the file). `tools/kit.py list skeletons` shows each skeleton's limbs and C names.

Caught by: the kit's refusals (a bone that moves or scales, morph targets, two root bones, see-through materials, a mesh
not bound or parented to a bone, past 254 limbs), `tools/test_anim.py` (the game's `SkelAnime` modelled on the C it
writes: the trial's flower drawn as glTF skins it, every frame), the generated-files check, `tools/check_objects.py`,
the templates' check (an actor of each kind animating a rig, a prop animating an object's skeleton), and the play test's
trial step "skeletons" (the trial's puppet and flower animating in the game), the companion's moves (its float playing
frame by frame as its C has it, its barrage's punches played and its float eased back into, its body moving in a time
stop) and the first boss's body (his poses' frames following the game's, his springs and layer moving him off them, held
still in a time stop).

## A piece from another game

`tools/kit.py new-foreign oot_<what> --from oot --kind object|data --object OBJECT_X [--reads SEG=OBJECT_Y] [--draw
S,...] [--about "..."]`: a piece of Ocarina of Time (an object of its, a model and what it reads) the player's own ROM
fills into the mod's at patching time. It writes the piece's line at the end of `src/mod_foreign.def` (its id the next,
its record and mark in the ROM's fill table), its description `tools/fills/<name>.py` and its hole (an object of the
mod's own, uncompressed, or a data file of its own). A piece of Super Mario 64 is `--from sm64 --kind object|data
--object MODEL_MARIO [--part-of <object line>]`: its description is a body (`sm64.BodyPiece`: the switch cases it
keeps and the list each part draws in each, `tools/kit.py sm64 geo` shows them) or a data piece of that object's
family (`--part-of`: its target the object's, as `sm64.AnimPiece` reads the lines of its own def, append only); look at
it with `tools/kit.py sm64 render OUT.png [--anim NAME --frame F,...] --piece` (local only, outside the repo: 0 pixels
differing from the reader's; `--lod medium` for a far body, a `BodyPiece` of `lod="medium"` whose `exclude`d parts the
near piece's lists draw). A voice is `--from sm64 --kind voice --bank N --samples SHORT=SAMPLE,... --part-of
<object line>` (`sm64.VoicePiece`; a sample of another bank `SHORT=BANK:SAMPLE`, Mario's other lines' bank 10): two lines a sample, its frames (`MOD_FOREIGN_SAMPLE`, `<name>_<short>`) and its
book (`MOD_FOREIGN_BOOK`, `<name>_<short>_book`), holes of the placeholders an instrument of them writes
([An instrument of the mod's own](#an-instrument-of-the-mods-own), `--foreign`). How the fill works and its rules' home: [Pieces of other games: the
fill](how-it-works.md#pieces-of-other-games-the-fill).

1. List its roots in `tools/fills/<name>.py`: the display lists, collision, skeletons and ranges the code names
   (`tools/kit.py oot object OBJECT_X` and `oot dl` show them, from your own ROM, numbers and names only), the other
   objects its lists read through a segment, packed in (`reads`, `--reads 4=OBJECT_GAMEPLAY_KEEP`), and the segments
   its drawing actor sets as it draws (`draw`, `--draw 8,9`), which the segment audit lets its lists call into.
2. With your OoT ROM (`MOD_OOT_ROM` its path): `tools/foreign.py write <name>` writes its program
   (`tools/fills/<name>.fill`: where its sources are, their sizes and sha1s, its ops), its size in its line and its
   header (`src/foreign/<name>.h`: the places in it the code names), then `tools/foreign.py table` the ROM's fill
   table. Never edit the program or the header: change the description and write it again.
3. Use it only where the code has asked `ModForeign_Has(MOD_FOREIGN_<NAME>)` (`src/mod_foreign.h`). An actor that draws
   an object piece starts from `tools/kit.py new-actor <Name> --kind prop --foreign <name> [--root ROOT]`: its profile
   names the piece's object, so the game never spawns it without the piece (`ModObject_Request` gives no slot for an
   absent piece's object, and a place line's actor comes only with a slot), and its Draw asks first. A look streamed
   from a piece's object (a `ModLook`'s, a wear's) never comes without it either (`ModObjStream_Start` refuses it), and
   a table's line (a `.def`'s) never names a place in a piece: draw it from code that asks. A place line puts
   it in a room ([A dungeon change](#a-dungeon-change)). An event that draws one is `--kind event --foreign <name>`
   ([A puzzle or event](#a-puzzle-or-event)). A quest step that needs a piece asks at its start, before it sets any
   flag or takes any item, and says what's missing, so a game without the piece never soft-locks: a talk's IF or a
   place line's condition asks with a `ModFlag` of kind `MOD_FLAG_FOREIGN` (its id the piece's `MOD_FOREIGN_*`, true
   while `ModForeign_Usable`: filled and its object the room's or given a slot), and a thing of Ocarina of Time's
   refused says so with the kit's notice, `MOD_FOREIGN_TEXT_NEEDS_OOT`, after its own line.
4. A step in the trial route (`tools/playtest/route.py`) that shows it in the game with `needs=("oot",)`, and its
   absent case with `without=("oot",)`, played on the hollow ROM ([A step in the play
   test](#a-step-in-the-play-test)). The trial's Master Sword (`Obj_Trial_Oot`, `oot_toki_objects`) is the example.
5. `scripts/check.sh` (`tools/check_foreign.py`), then a build with your ROMs (`MOD_OOT_ROM=... scripts/build.sh`):
   it checks the program against your ROM, fills the built ROM as the patcher does, walks the piece's display lists
   and scans every file to be published for a run of it. CI does the same with the `OOT_ROM_URL` secret
   (docs/github-build.md, "The secrets").

A piece the mod changes, or draws something of its own with: never a byte of it changed by hand. A run of it reshaped
as it's filled is an `xforms` line of its description (a transform of `tools/fillkit.py`'s `TRANSFORMS`, its numbers
the mod's own: `vtx_taper` makes a blade sleeker); a transform the kit lacks goes into fillkit, pure and integer-only,
with hand-worked cases in `tools/test_fill.py`. A reshaped twin of another piece names it (`SAME_ROOTS_AS`), so the
same code draws either. What the mod draws with it (an aura round it, a burst) is its object's own data beside the
hole: `new-foreign ... --model tools/gen_<x>_model.py` writes the generator (`MODEL`, from
`tools/templates/foreign_model.py.in`: a stand-in on `modelkit`), every global named after the object, anything laid
over the piece standing off it a twentieth of its size ([A model](#a-model)); a check with the ROM measures that it does
(`tools/check_measured.py`, as the awakened Master Sword's aura, `tools/gen_master_aura_model.py`).

Rules: a piece of another game reaches the game only through the fill: its hole (zeros in the patch), its committed
program of derived numbers and the patcher, never a byte of it in the patch or the repo (a model of Ocarina of Time or
Mario 64 is read by its reader and filled by the patcher, never imported, converted or copied into `assets/`). The
list is append only (a line's place is its id). Every use of a define of its header sits in a function that asks
`ModForeign_Has` of that piece before it, never in a header, a table's line (a `.def`'s) or at file scope; a step that
needs it asks before it changes anything. Its program's own words (`put32`) stay under a sixteenth of the piece and 4
KB: what the mod adds to a piece is its own code, not bytes in the program. Only the readers and the fill's tools read another game's ROM. A
build without the other games' ROMs makes the same ROM and `.bps`, and the game says what's missing where a piece is
needed.

Caught by: `tools/check_foreign.py` (the line, its files and their formats, the call rule, the holes uncompressed and
every other file still compressed, who reads another game's ROM; with a built ROM, its table and holes),
`tools/test_fill.py` (the patcher), `tools/foreign.py verify` (a build with the ROM: the program against it), the
build's segment audit and leak scan, and the play test's steps.

## A scene of another game's

`tools/kit.py new-foreign oot_<what> --from oot --kind scene --scene SCENE_X --rooms 0,1 [--title "Its Name"]
[--text-from 0x.. --text-to 0x..] [--about "..."]`: a scene of Ocarina of Time's (its rooms' models, its collision, its
light settings), played as a scene of the mod's own. Its pieces are the scene file's and one a room's, each filled from
the player's ROM into the hole that ends its file; what's around them (the scene's and rooms' headers: spawns, exits,
actors, objects, materials, music, the ways between rooms) is the mod's, written by the scene generator from a
`scenekit.ForeignScene` description. The Temple of Time (`tools/scenes/mod_temple_of_time.py`) is the example.

1. It writes the scene's line (`src/mod_scenes.def`, `SCENE_DRAW_CFG_MAT_ANIM`), the pieces' lines
   (`src/mod_foreign.def`, `MOD_FOREIGN_SCENE`), their fill description (`tools/fills/oot_<what>.py`, a
   `ScenePiece`), its title's message, and its description `tools/scenes/mod_<what>.py` from
   `tools/templates/foreign_scene.py.in`; with your OoT ROM it fills in the scene's own spawns (all start mode B, named
   `SPAWN_<n>`), its halls, its exits' count and its rooms' echo, writes the programs and headers (`tools/foreign.py
   write`, `table`) and the scene's files.
2. Make it yours in the description: name each `Spawn` (`name="PAD"`: `MOD_<SCENE>_SPAWN_<NAME>` in
   `src/mod_scene_names.h`) and set it on a floor read from the ROM (`tools/kit.py oot scene SCENE_X`: its floors,
   numbers only), every spawn start mode B; name the spots a part's actor or the play test walks Link to as
   `Landmark`s (`MOD_<SCENE>_LANDMARK_<NAME>_X/_Y/_Z/_ROOM`, and `scene.landmark(name)` in Python; a spawn is one too),
   and an actor's `Place` another actor aims at with `name=` (`MOD_<SCENE>_PLACE_<NAME>_X/_Y/_Z/_ROOM`); each exit (`exits`, the first exit 1) and the floor that leads to it (`ExitFloor`: its polygons' box, for the play
   test); each `ForeignRoom`'s actors and the objects they need; the ways between rooms (`hall`, `opening` or `hole`:
   the scene's own walls are its model's); a `ForeignTint` for each segment its lists read a colour from (one key,
   never a bake: the game's own lighting stays off); its music and ambience. Then `tools/kit.py scene-files
   mod_<what>`. The scene's restrictions are its line's (`RESTRICTIONS_SET`, the game's order).
3. Everything else is a scene of the mod's own's and a piece's: a part's actor uses the named spawns and landmarks,
   never a number by hand; an exit to it is `ENTRANCE(MOD_<SCENE>, MOD_<SCENE>_SPAWN_<NAME>)`, and the kit's
   `onSceneEnter` turns an entrance into it without its pieces into the kit's way out (`MOD_FOREIGN_WAY_OUT`, South
   Clock Town), so no step needs to ask before going there; a step that plays it is `needs=("oot",)` with its absent
   case `without=("oot",)`.

Rules: its pieces are filled from the player's ROM only, never a byte of them in the repo; each hole is the last line of
its file (`u64 gMod<Piece>[0x<SIZE> / 8] = { 0 };`), its segments uncompressed, and its size counted apart from the
scene's own bytes (`tools/check_sizes.py`); its description names its pieces in order (`foreign_pieces`); it has no
way back (Link leaves by its exits); its draws read only segments it gives a material.

Caught by: `tools/check_foreign.py` (the pieces, their holes and the scene's rule), `tools/check_scenes.py` (the
scene's line and its files, linked), `tools/check_sizes.py` (the holes), the build with your ROM (the fill), and the
play test's Temple steps.

## A title card

No command: a few lines in the actor's generator (its `--hud` file, or a generator of its own, like `gen_march.py`):
`texkit.card(subtitle, title, scale, width, height)` and `texkit.rom_textures(cards, hints)`. `card`
refuses a size the game can't draw (`check_card_size`: width a multiple of 8, height at most twice 4096 / width; in
practice 128 wide and up to 64 tall) and a subtitle wider than the card (21 letters at most on a 128-wide card). A
title line too wide for the card at its spacing is drawn tightened, word by word (`texkit.card_line`: "OSSUARY KING" and
"FROST WARDEN" at twice the size), and one that still doesn't fit is refused: shorten it. The boss templates start with none (`<BOSS>_TITLE_TEX` and the name's
`<BOSS>_NAME_TEX` are `NULL`, nothing in the overlay) until its generator writes one and they name it.

Show it with `ModBoss_ShowTitleEx(play, tex, width, height, x, y, silent)`, or `ModBoss_ShowTitle` for 128x40 at the
game's place with the sound (`silent` when a fanfare plays). The kit copies the card, so the actor that showed it can go
at once: nothing waits for a card. Wait for `ModBoss_TitleShowing` before showing one over another. A title that's a
message rather than a texture (a Zelda maker project's boss: its name is one of the project's messages, in the
title-card box) is `ModBoss_ShowTitleText(play, textId)`, the say kit's (`src/kit/mod_boss_say.inc.c`): the game's own
title card of a message, as it names a place, fading by itself; it isn't shown over another message or in stopped time
(false), and `check_kit_calls.py` keeps `Message_DisplaySceneTitleCard` to it. A card is shown for a moment of the
story, so it's kept in the ROM only, not in the overlay for the boss's whole life: its generator writes it with
`rom_textures` (global under `MOD_TITLE_STATIC`, declared extern otherwise) into a file of its own (`<actor>_hud.inc.c`,
a `check_generated` line), the title cards' ROM file (`src/static/mod_title_static.c`) includes it, and the actor
includes it too and passes the card's address; the kit reads it from the ROM (`ModBoss_TitleInRom`), a bar's name too
(rows of such a card: the second boss's; or a 128x16 card of its own: the third boss's). Every card of the mod's is kept
so (the first boss's are in his streamed objects).

Rules: a title card is shown only with `ModBoss_ShowTitleEx` or `ModBoss_ShowTitle` (128x40): the kit copies the card,
so the actor that shows one can go at once, and none waits for it. Its texture is in the ROM only, its generator's
`--hud` file on texkit's `rom_textures()`, which the title cards' ROM file includes, its address passed to
`ModBoss_ShowTitleEx` (read into the kit's copy as it's shown), never a texture held in an overlay or the code
segment. Its size is one the game can draw (a width a multiple of 8, a height at most twice 4096 / width).

Caught by: the kit-call lint (`TitleCard_InitBossName` and `titleCtx` outside the kit); the generated-files checks.

## A HUD hint

No command: a hint is a strip of the pixel font, asked for every frame it shows, and the HUD's hint stack draws it
(`src/mod_hud.h`).

1. The texture from the feature's generator: `texkit.hint(text)` (one line of the pixel font, IA8 128x16) passed to
   `texkit.rom_textures(hints=...)` in its `--hud` file (a `check_generated` line), which the hints' ROM file
   (`src/static/mod_hint_static.c`) includes, and the feature too, for the hint's address.
2. `ModHud_Hint(play, owner, tex, x, y, r, g, b, a)` every frame it shows, from the actor's Draw or a module's `drawHud`
   row, never from Update (a frozen actor doesn't update, so its hints would vanish). The lines one owner asks for one
   after another are a block: the stack draws them where they asked to be, or, over another feature's hints asked
   before them this frame, above those, kept together.
3. Its texture is in the ROM only, never in the overlay or the code segment: the HUD reads it (its band of rows,
   `MODHUD_HINT_BAND_TOP` and `_ROWS`, the rest empty, CI4 after its palette: `rom_textures` refuses one that isn't so)
   into a slot of its cache in the code segment the first frame it's asked for, and draws it from there while it's asked
   for, just as the IA8 strip would look. The cache has `MODHUD_HINT_SLOTS` (8, 800 bytes each): the most that show at
   once, the companion's three beside the colossus's five. A block with a hint that finds no slot (or no room in the
   stack) shows none of its hints that frame, whole a frame or two later, never in part. A feature whose hints can show
   with more than that shows them only where they can't (the fire power's only where the fire can be used, out of a
   vehicle and a disguise), or raises it, on purpose (its bytes are the code segment's). A pouch item's are a section of
   `mod_item_textures.inc.c` (the fire power's: its item module's `hint_textures()`).

Rules: a control hint on the HUD is asked for with `ModHud_Hint` (`src/mod_hud.h`) every frame it shows, from Draw or a
`drawHud` row (never Update: a frozen actor's would vanish), never drawn by hand: the stack keeps two features' hints
from overlapping. Its texture is in the ROM only (`rom_textures`, `src/static/mod_hint_static.c`, read into the HUD's
cache the first frame it's asked for), never one held in an overlay or the code segment. A number is `ModHud_Number` and
a meter a `ModHudMeter` (below), asked for the same way. `drawHud` also runs while the game is paused, when Player's
overlay may be gone: nothing there may call into Player (nor ask `MOD_LINK_CUTSCENE_CAN_START`). Never draw a hint with
a texture rectangle of its own: two features' would overlap (the companion's, telekinesis's and the fire power's did).

Caught by: the generated-files check (`rom_textures` refusing a hint with ink outside the band or more than 16 values,
or a band or palette that isn't `mod_hud.h`'s); the size budget.

A **number** on the HUD (a score, a count) is `ModHud_Number(play, value, digits, x, y, r, g, b, a)` the same way:
asked for every frame it shows, from Draw or a `drawHud` row, drawn in the game's own counter digits with the hints.
An **icon** of the interface's own beside it (a counter is an icon and a number) is `ModHud_Icon(play, icon, x, y, a)`,
asked for the same way: `MODHUD_ICON_SMALL_KEY` is the small key counter's, which the game shows only in its temples,
so a scene of the mod's whose doors take the game's small keys asks for it and its count where the game puts them.

A **meter** on the HUD (a row of icons that fill and empty, a timing bar) is a `ModHudMeter` drawn by the overlay kit
`src/kit/mod_hud_meter.inc.c` (`#include "kit/mod_hud_meter.inc.c"` after the file's own header; its bytes are the
includer's): fill in its `style`, `owner` and colours (`rgba`) every frame it shows and call `ModHudMeter_Draw(play,
&meter)` from Draw or a `drawHud` row, never Update.

- `MODHUD_METER_ICONS`: `tex` (RGBA32, `texSize` square), `count` icons each `size` square, `rgba[i]` each icon's colour
  (how full it is: its alpha is its own times the hearts'). The kit places it under Link's hearts and magic meter, by
  his heart containers and magic level, and under any meter before it this frame.
- `MODHUD_METER_BAR`: `x`, `y`, `w`, `h`, the target zone `zoneFrom` to `zoneTo` and the `marker`, all in pixels from
  its left; `rgba[0]` to `[3]` its frame, body, zone and marker. Where it asks to be, or up above a meter before it.

Where it went is written back into the meter (`x`, `y`, `w`, `h`), placed clear of this frame's others (`ModHud_Meters`
keeps where they went), and the hints stack clear of it. At most `MODHUD_METERS_MAX` a frame. Never a meter or a bar of
`gSPTextureRectangle` or `gDPFillRectangle` by hand: it would draw over the hearts, the magic meter or another feature's
hints.

## Saved state

Saved state goes in one of two places (`kit.py list flags` shows both, with what's free):

- **`SaveInfo.modSave`** (`src/mod_save.h`), by default: a field taken from the end of `unused`, zero meaning "not
  yet", its size fixed (0x54). The Song of Time doesn't clear it: a per-cycle field is cleared by its module's
  `onCycleReset`. A boss's stage and flags are the boss kit's `ModBossSave` (its line in `sBossSaves`), already there:
  SESSION, CYCLE or FOREVER.
- **A week event bit**, through the save-flag registry: a row of `tools/mod_flags.py` (`flag`, `bits` or `field`,
  with its byte, bits, lifetime `keep`/`cycle`/`keep+crash`, owner and what it is), then
  `tools/mod_flags.py` to write `src/mod_flags.h` again. Read it by its generated name (`CHECK_WEEKEVENTREG(...)`, or
  the byte's name and mask). Only a few spare bits are left, and the pouch's flags take them (`new-item` does that).
- **A place flag**, a puzzle's or an event's (or a place line's condition's): a row of the registry's `PLACES`
  (`place(name, bit, lifetime, owner, what)`: `MOD_PLACE_FLAG_*`, `keep` from bits 0-63 or `cycle` from 64-127, which
  the Song of Time clears), a bit of `modSave.placeFlags`, read and set as a `ModFlag` of kind `MOD_FLAG_SAVED`
  (`ModFlag_Get`/`_Set`, `src/mod_event.h`) by its name. `new-actor --kind event` adds its actor's.
- **A quest's step or a minigame's best score** are the quest log's and the minigames' own (`modSave.questSteps` and
  `gameBest`, the area's last 16 bytes): a line of `src/mod_quests.def` or `src/mod_games.def`
  ([A quest](#a-quest-and-the-journal), [A minigame](#a-minigame)), never a field of your own. A table reads and moves
  a quest's step as a flag, a `ModFlag` of kind `MOD_FLAG_QUEST` (`MOD_QUEST_FLAG(quest, step)`), never a place flag
  that copies it.

Rules: a week event flag or byte is a row of the save-flag registry (`tools/mod_flags.py`, which writes
`src/mod_flags.h`, persistence included; run it again after a change), never a `WEEKEVENTREG_n_m` or `weekEventReg[n]`
by number, and never a bit the game uses. Only a few spare bits are left, so new saved state goes in `SaveInfo.modSave`
(new fields at the end, zero meaning "not yet", its size fixed; a per-cycle field cleared by its module's
`onCycleReset`). What a puzzle, an event, a person or a shop keeps (its puzzle done, a gift given, what's sold once) is
a place flag (a `PLACES` row, a `ModFlag` of kind `MOD_FLAG_SAVED`), never a week event bit or a latch of its own; an
enemy's staying dead is a flag in its params ([An enemy](#an-enemy)), a song's learned state its `keep` place flag ([An
ocarina song](#an-ocarina-song)), a boss's story its `ModBossSave` line. Changing how something already saved is kept
(moving a flag, an id) is a migration: raise `MOD_SAVE_VERSION` and add a step to `ModSave_OnSaveRead`
(`src/code/z_mod_save.c`), which runs as a file is read in (the dispatcher's `onSaveRead`) on every file below that
version; each step must give the same file however often it runs, and `tools/test_save_migration.py` runs it on the
host. A flag that moves leaves its old bit as a `retired` row (`flag(..., RETIRED, ..., to="its new row")`), read only
by the step that moves it (version 2's `sMovedToPlaces` for a week event bit become a place flag), and the bit is never
handed out again. Never a cleanup, and never at a scene start.

Caught by: `tools/mod_flags.py --check` (no shared bits, no mod bit without a row or named by number, no row the game
reads or writes; no place flag without a row, a `MOD_FLAG_SAVED` by number, or `placeFlags` touched outside the kit's
flags); the generated-files check for `src/mod_flags.h`; the compile-time checks that `modSave` is still at 0xDF4 and
0x54 long.

## A dungeon change

A room of the game's changed: an enemy taken out or put in, a pot made a chest, a door locked or left out, a door out
of the scene, an exit sent elsewhere, its grotto holes sent elsewhere. Each is a line of the scene additions table, `sPlaceLines`
(`src/code/z_mod_place.c`, `src/mod_place.h`; [how-it-works.md](how-it-works.md), "Places").

1. `tools/kit.py room <SCENE_X> [room]` prints what the scene has, from your own extracted ROM (build the decomp with
   your ROM once): each room's actors by layer with their places, rotations, params and half-days, its objects, the
   doors between rooms, and the exits its floors and actors name. Numbers only, to your terminal: never copy them into
   the repo but as a line's fields. `tools/kit.py room <SCENE_X> [room] --at x,z` (or `x,y,z`) prints the ground at a
   point as the boss kit reads it (each floor's height, land, water, void or exit, safe or not, the ceiling and walls),
   with a `--pos` ready for an ADD's or a DOOR's line. `tools/kit.py room --find ACTOR_X` lists every placement of an
   actor over the game's scenes with its commonest params, working values to start an ADD's from (read them against its
   source); `room SCENE_X --into` the exits leading into a scene.
2. `tools/kit.py new-place add|skip|replace|door|exit|transition|grotto <SCENE_X> [--room N] [--actor ACTOR_X]
   [--new-actor ACTOR_Y] [--params P] [--pos x,y,z] [--rot x,y,z] [--new-pos x,y,z] [--exit N] [--to SCENE,spawn]
   [--object OBJECT_X] [--flags ...] [--half-days ...] [--about "..."]` writes the line above the table's end, from `tools/templates/place_line.c.in`: an entry is named
   by its actor and its exact place (never its index), an added actor's object is its profile's, a door out of the
   scene gets the scene's next exit from 0x40, and `exit --new` is a threshold's new exit, 0x12 ("A solid piece").
   With your ROM extracted, the fields can be read from it instead of
   typed: `--entry ROOM:INDEX[@LAYER]` (a skip or a replace) and `--door INDEX[@LAYER]` (a transition) take the
   actor, its place and its room from the list as `kit.py room` numbers it (the line still names actor and place);
   `--on-floor` with `--pos x,?,z` (an add or a door) puts it on the floor there, refusing water, an exit, a void or
   no floor, and lists the walls, actors and spawns near it; `--near-spawn N` or `--near x,z` (a door) finds a place
   and facing on open, flat ground a few steps out, as the trial's door is found (`scenekit.door_spot`). An actor
   whose profile names `GAMEPLAY_KEEP` but that picks its object by its params (`Object_GetSlot` in its source: it
   kills itself without it) is warned of: give it `--object OBJECT_X` (`check_places.py` takes another object only
   for such an actor, `scenekit.picks_object`): without it the line asks for nothing and the actor never appears (an
   `Obj_Kibako` crate's params bit 15 picks `OBJECT_KIBAKO`, which few rooms load). `--flags NOT_ENEMY,ALL_ROOMS`
   (an add) or `--flags LEAVE_OUT` (a transition) sets the kind's flags, `--half-days day|night|HALFDAYBIT_*` its
   condition's half-days (an ADD's are its actor's own: the dusk or dawn that ends them takes it away).
3. Give it its condition by hand (`ModCond`, `src/mod_event.h`; a boss's `ModBossCond`): the half-days (an ADD's are
   its actor's own), a flag needed or one not (`ModFlag`: a switch, a room's clear, a chest, a week event flag by its
   name, a place flag, `{ MOD_FLAG_SAVED, MOD_PLACE_FLAG_* }`, an event's saved state, or a boss's story at least at
   a stage, `{ MODBOSS_FLAG_STAGE, MODBOSS_STAGE_FLAG(ACTOR_BOSS_X, STAGE) }`), an item, `MODCOND_ANY_LAYER`
   to hold on the scene's cutscene layers too, `MODCOND_VARIANTS` for its variants.
4. An added actor brings its own assumptions (a parent, a path from the scene's list, a cutscene, a switch flag another
   actor uses): check its params against its source. A door out of the scene goes against a wall (Link opens it from
   either side); `MODPLACE_WAY_BACK` makes the scene it leads to take him back to it with an exit 0xFFFF. An exit
   sent elsewhere can land Link at a spot of its own in a scene of the game's, not one of its spawns
   (`new-place exit ... --arrive x,y,z --arrive-room N --arrive-yaw D`, `MODPLACE_ARRIVE`): a void-out or game over
   there brings him back to that spot; it's the scene's only line leading there. A GROTTO (`new-place grotto <SCENE_X>
   --to MOD_<SCENE>,<SPAWN> [--variants]`, every room unless `--room`) sends the scene's grotto holes into a scene of
   the mod's whose way out is the way back, Link coming back out of the hole he fell through; whatever the game's
   grotto there held is gone while it holds (the player's manual says so).
5. Run `scripts/check.sh`, and play-test it at every half-day, after a void-out, after a game over and after the Song
   of Time. A line that brings one of the mod's own actors into a scene of the game's (an ADD, a REPLACE's new actor)
   needs a memory moment there waiting for it (a `memory_scenario` row of `MEMORY`, `giants_view` for the Giants'
   view): check.sh's `test_place_moments` fails until it has one ([A step in the play test](#a-step-in-the-play-test),
   step 6).

Rules: a change to a vanilla room's actors or exits (an actor added, one of the room's own left out or replaced, a door
out of the scene, an exit sent elsewhere, a door between rooms changed) is a line of `sPlaceLines` under its `ModCond`
(`tools/kit.py new-place`), its entry named by its actor and exact place, never its index; never a patch edit or an
actor's own scene test. Link landed at a spot of a vanilla scene that isn't a spawn is an exit's `MODPLACE_ARRIVE`
(the game's respawn data), never a spawn or entrance list of the mod's. What a room has comes from `tools/kit.py room`,
read from your own ROM and printed, never copied into the repo but as a line's fields. A
line's condition is asked when the game spawns the room's actors (as it loads, at each dawn and dusk Link spends in
it): what changes when a switch is hit mid-visit is an event's actor, not a line (a SKIP whose flag is set mid-visit
brings its entry back as the room next loads). A dawn's or a dusk's pass happens only where the scene's clock (En_Test4)
has the scene's own day-turning cutscene to hand the room's list back with: a scene of the mod's own has none, so there
a line's condition (its half-days too) is asked only as a room loads. A room once cleared spawns none of its enemies
again, a SKIP's or an ADD's among them (`Actor_Spawn`'s own test of the profile's category). The trial build plays every
kind (the play test's "place lines" steps). A TRANSITION is asked once, as the
scene starts, before Link is spawned (never what he wears); an EXIT every frame. A line never names a room by
`MODCOND_ROOM` (its own room is asked), another scene, or a boss's stage. What no line does: a loading zone in a vanilla
floor (but the threshold's: [A solid piece](#a-solid-piece)), a new spawn point, a door joining other rooms. A line that
brings one of the mod's actors into a scene of the game's gets a memory moment ([A step in the play
test](#a-step-in-the-play-test), step 6).

Caught by: `tools/check_places.py` (a real scene, actors and objects, entrances with that spawn, exits in range and
sent once, one line per entry, fields its kind doesn't read 0, at most `UNDO_MAX` SKIP and REPLACE lines a room, and
with your ROM extracted, each line's room the scene's, what an ADD or REPLACE puts in standing on the scene's floor
(not an exit's, a void or water: `--off-ground`, `MODPLACE_OFF_GROUND`, for a view, a flyer or something on a moving
platform), an actor whose data is a sub-keep's (Obj_Switch, Door_Ana...) only where the scene loads it (a scene of
the mod's own by its description, without the ROM), a DOOR on flat, dry ground with room before it, an EXIT one the scene
names, each SKIP, REPLACE and
TRANSITION naming exactly one entry and its half-days meeting the entry's; `scripts/build.sh` runs these with the ROM
there); the templates' check (a line of each kind compiled); the size budget.

## A puzzle or event

Something in a room that happens on its own time: a switch that makes a chest appear, a line Link crosses that starts
a short cutscene, a song played at a spot, a room whose enemies must all be beaten before its doors open. It's an
actor of the mod's on the kit's general names (`src/mod_event.h`), placed by a line of the scene additions table.

1. `tools/kit.py new-actor <Prefix_Name> --kind event [--about "..."]`: as an actor, from
   `tools/templates/event.c.in`, a small whole puzzle (unseen; it waits on its switch flag, then a short side
   cutscene shows a chest appearing, its place flag is set, and the chest stays), with its place flag, a `cycle` row of
   the save-flag registry (`MOD_PLACE_FLAG_<NAME>_DONE`, `mod_flags.h` written again). Its options: `--keep`, its
   place flag a `keep` row from the free keep bits (it outlives the Song of Time); `--object <name>`, it draws an
   object of the mod's own (`new-model <name> --object`), the object the room lists; `--foreign <piece> [--root DL]`,
   it draws a piece of another game's under `ModForeign_Has` ([A piece from another game](#a-piece-from-another-game));
   `--solid`, a seal Link walks into: a `DynaPolyActor` whose shape is a line of `src/mod_solids.def` (its own, a
   stand-in block until it's made), put on with `ModSolid_Attach` while it stands and asked again every frame it's
   refused (`MODSOLID_WAIT` or `_REFUSED`: never killed, never let through), taken off as it gives way at its cue and
   in Destroy; its chest left out, it draws nothing once it's given way. `--solid` goes with `--keep` and `--object`,
   never `--foreign` (a seal's shape is the mod's own).
   A seal seen through (a barrier of light) stands on an invisible shape of the "screen" surface (Link and the actors
   stop at it, the camera and projectiles pass) and draws its object; what breaks it is read with `ModHurt_Read` on
   colliders and a damage table of its own (`hurt.source`, `MOD_SRC_*`: every other blow a `MOD_DMGEFF_CLANG` line),
   never a collider's hit read by hand. `Obj_Tot_Barrier` is the example: the Door of Time's barrier, broken only by a
   light arrow (its keep flag), and the Temple's sealed way out.
2. Make it what it is. What it waits for is a `ModTrigger` (`ModTrigger_Flag` on a switch, a room's clear or a place
   flag; `_Line`, `_Circle`, `_Box`; `ModTrigger_Set` for a room, a material, a song, a talk, a cutscene's end, a
   timer), set up with `ModTrigger_ForCutscene(&trig, frames)` after its setter when it starts a cutscene
   (`ModTrigger_ForReadyLink(&trig, frames, 0)` when Link walking up starts it: never with him in mid-air). A "beat them
   all" room: `ModRoom_Init` (its walk-in on the side gate), `ModRoom_Seal(&room, play, MOD_SEAL_WAYS |
   MOD_SEAL_CLEAR)`, its enemies a `ModSpawns` (claimed: the gathering and telekinesis leave them alone), and
   `ModRoom_Clear` once they're gone. Its rewards: `ModReward_Chest`, `_Drops`, `_Offer` (a mod item:
   `ModItem_Give`, or held up by the give kit); a chest that holds a mod item is the give kit's `ModChestMod`
   (`src/mod_give.h`, `kit/mod_give.inc.c`: `ModReward_ChestModInit(&chest, item, text, &cam_or_NULL, opened)` from
   Init, `ModReward_ChestMod` from its update: Link's A in front of it (offered only on the side gate), his
   chest-opening animation, the lid
   (`chest.lid`, its own model turned by it), the fanfare, what's in it rising (`ModReward_ChestModRise`), then the item
   held up; `ModReward_ChestModEnd` in Destroy), never a chest's hold-up by hand. The game's objects it needs:
   `ModObject_Request` (`ModObject_RequestEx(..., MODOBJECT_PERSIST)` for one kept through room changes). The room's, its spawns' and its chest's functions
   are the room kit, an overlay kit the template includes after `mod_event.h` (`kit/mod_boss_room.inc.c`).
3. Its cutscene is the boss kit's director (`ModBossCs`, its shots the camera's rigs), begun only on the frame
   `ModEvent_CanStartCutscene(play)` (the side gate) and a `ModBossCsGate` both say so; `ModBossCs_End` in Destroy.
4. Its saved state is its place flag (`ModFlag` of kind `MOD_FLAG_SAVED`): `cycle` as the template's (with the scene's
   switch and chest flags), or a `keep` row of its own if it should outlive the Song of Time. A switch flag of the
   scene's (`MOD_FLAG_SWITCH`) is enough for what lasts a visit or a room.
5. Place it with `tools/kit.py new-place add <SCENE_X> --room N --actor ACTOR_<NAME> --params 0xNNNN --pos x,y,z`
   once `scripts/check.sh` has copied it into the decomp (`kit.py room SCENE_X --flags` prints the switch, chest
   and collectible flags the scene's actors name and the free ones by range: pick free ones; `new-place` says when
   the line's switch flag is one they name, and `scripts/check.sh` notes it, never refuses it). Run `scripts/check.sh`, and play-test it, with a boss fight on nearby too.

Rules: a puzzle or an event starts from `new-actor --kind event` and uses the general names (`src/mod_event.h`:
`ModTrigger`, `ModFlag`, `ModCond`, `ModRoom`, `ModSpawns`, `ModReward_*`...; the room's, spawns' and chest's
functions the room kit, `src/kit/mod_boss_room.inc.c`, which it includes), never a boss's names for them (the macros
of `src/mod_boss_names.h`: [the general names](#the-general-names-for-puzzles-and-events)), and its saved state is a
place flag, never a week event bit or a latch of its own ([Saved state](#saved-state)). Its
cutscene waits on the side gate (`ModTrigger_ForCutscene`, `ModRoom_Init`, `ModEvent_CanStartCutscene`): one started
mid-fight holds Link while a boss goes on attacking, and two cameras break each other. What it can't see while frozen (a
song, a talk, a cutscene's end) is taken once, by the first to ask (`ModNote_*`): an event and a boss waiting for the
same song race for it. A claim on its adds lasts until the scene ends or a boss fight does. Everything from its own
update, so a time stop freezes it.

Caught by: the templates' check (the event template, and a file using every name of `mod_event.h` once, compiled with
GCC and IDO), `tools/mod_flags.py --check` (its place flag a row, named), `tools/check_places.py` (its line), the actor
table and traits checks, the size budget.

## A flashback

What Link remembers, played in the scene he remembers it in, and Link brought back to the very spot he left: the sword
master's flashback of the Temple of Time (`En_Toki_Flashback`) is the example. Two actors make one: the one who sends
him (a person, at the end of a talk) and the remembered scene's director, an event of the mod's.

1. The sender: on the frame its cutscene may begin (no box up, `ModEvent_CanStartCutscene`, a `ModBossCsGate`), it
   begins its cutscene on the kit's director (`ModBossCs_Begin`: Link held by the cutscene's own hold, letterboxed;
   `ModBossCs_End` in its Destroy), then `ModPlace_MarkReturn(play)` (his spot, facing and room kept), then
   `ModScene_Go(play, ENTRANCE(...), TRANS_TYPE_FADE_WHITE, ...)` each frame until it's true, and on that frame
   `ModScene_Carry(MOD_CARRY_FLASHBACK)` (refused for good, its piece gone: `ModBossCs_End` and a line of its own).
   Only where no way back is pending: Mark overwrites it (its actor is a respawn writer, never in a scene whose way
   out is the way back).
2. The director: `tools/kit.py new-actor <Prefix_Name> --kind event [--foreign <piece> --root ROOT | --object NAME]`,
   placed in the remembered scene by its own spawn, out of every shot. Its Init kills it unless
   `ModScene_InFlashback()`; the scene's story actors stand down while it's on (they kill themselves in Init: never
   attach, speak or move a quest on). Its cutscene is the kit's director on the side gate, Link reserved for it from its
   first frame (`ModHold_Reserve`) and hidden while it holds him (`cam.hideLink = MODBOSSCAM_HIDE`: he only remembers);
   a white cover (`ModBossFlash`) over everything until it begins, the HUD kept down under it (`ModBossCs_HideHud()`,
   each frame it waits); a song's melody heard in it is `ModSong_Hum` (faint and slow, no box), called after the white
   fade has landed (the scene's start stops one). A flashback of several shots in several rooms of the scene goes from
   one to the next with `ModScene_Go` under the white, carrying `MOD_CARRY_FLASHBACK` on (each shot a director of its
   own, by its params).
3. Back: its last shot played through, under the white, `ModPlace_GoReturn(play, TRANS_TYPE_FADE_WHITE,
   TRANS_TYPE_FADE_WHITE, -1)` each frame until it's true, and on that frame `ModScene_Carry(MOD_CARRY_FLASHBACK_BACK
   | MOD_CARRY_FLASHBACK_SEEN)`; its Destroy takes `MOD_CARRY_FLASHBACK` (`ModScene_Done`) and ends its cutscene.
4. What it taught is given back home, by the sender, never in the remembered scene: in its Init, on
   `ModScene_Arrived(MOD_CARRY_FLASHBACK_BACK)` it takes `_BACK` and `_SEEN` (`ModScene_Done`, whether it stays or not)
   and, only with `_SEEN`, gives it (`ModSong_Recall`, the quest's step by its talk's FLAG line); without, a line of
   its own, and the flashback can be asked for again. The director sets no saved state.
5. Its steps (`needs=("oot",)` for a piece of another game's, with the absent case's `without=`), and a MEMORY scenario
   for its heavy moment ([A step in the play test](#a-step-in-the-play-test)).

Rules: the mark and the return are the place kit's (`ModPlace_MarkReturn`, `_GoReturn`), never the respawn data or
`nextEntrance` by hand; a file that calls `ModPlace_GoReturn` asks `ModScene_Arrived` of a mailbox bit that a file
calling `ModPlace_MarkReturn` carries. Nothing is learned or set in the remembered scene: a power-off or a game over
there leaves the story where it was. The mailbox bits are `mod_scene.h`'s, their behaviour there; the round trip's is
[Places: the scene additions table](how-it-works.md#places-the-scene-additions-table), its round trip.

Caught by: `tools/check_kit_calls.py` (the mark and the return paired, `RESPAWN_MODE_UNK_3` written only by the place
kit), `tools/check_scenes.py` and `scenekit.RESPAWN_WRITERS` (the sender never in a scene whose way out is the way
back), and the play test's steps.

## An enemy

Something that fights Link and isn't a boss: a Keese of the mod's own, a knight guarding a door, a swarm in a fight
room, a lurker only the Lens of Truth shows. It's an actor of the mod's on the kit's general names for fighting
(`src/mod_enemy.h`, which includes `mod_event.h`'s), placed by a line of the scene additions table or in a room of a
scene of the mod's own.

1. `tools/kit.py new-actor En_<Name> --kind enemy [--about "..."]`: as an actor, from `tools/templates/enemy.c.in`, a
   small whole enemy (it waits until it notices Link, closes in, warns of its bite with a ring of flames and bites,
   takes blows against its damage table, is stunned, burnt, frozen or lit, flinches, and dies the game's way with a
   drop; its params say whether it stays dead; its own first bit hides it but to the Lens).
2. Make it what it is. Its model from a generator (drawn in place of the template's flame); its body's points for
   `ModStatus_Draw`; its attacks lines of its `ModAttack` table, each a `ModMove` timeline with its tell (`ModWarn`,
   `ModGlint`) and its blow (`ModStrike` with a `ModHit`, or a `ModHitbox` for a collider's blow that burns, freezes or
   shocks); its damage table's lines (a weakness `MOD_DMG_X2`, an immunity `MOD_DMG_IMMUNE` with `MOD_DMGEFF_CLANG`).
   More of it: `ModLobs`, `ModHazards`, `ModGrab`, `ModParts` (a body of parts, two colliders), `ModTrail`, `ModFx_*`
   (`ModGrab`'s, `ModParts`' and `ModDeath`'s functions and `ModWaterFx_Update` are overlay kits its C file includes
   after the header: `kit/mod_boss_grab.inc.c`, `kit/mod_boss_parts.inc.c`, `kit/mod_boss_death.inc.c`,
   `kit/mod_boss_fx.inc.c`).
   Its health starts with `ModHealth_InitEnemy`; its death is `ModEnemy_Die` (the overlay kit,
   `src/kit/mod_enemy.inc.c`, which its C file includes after the header).
3. Its Tatl hint, if it has one: `actor.hintId` (`ModTatl_SetHint`), its text with `kit.py new-text`.
4. Place it: `tools/kit.py new-place add <SCENE_X> --room N --actor ACTOR_EN_<NAME> --params
   "MODENEMY_PARAMS(drop, flag, how)" --pos x,y,z --rot 0,y,0` once `scripts/check.sh` has copied it into the decomp,
   or a `Place` with the same params in a room's description. `drop` is one of the game's tables (0x00 to 0x100 by
   0x10: 0x90 always rupees, 0x00 a little of anything) or `MODENEMY_NO_DROP`; `how` is `MODENEMY_STAY_SWITCH` (the
   room's switch flag `flag`: `kit.py room SCENE_X --flags` prints the ones in use and the free ones; 0x00-0x3F last the cycle, 0x40-0x5F the
   visit, 0x60-0x7F the room),
   `MODENEMY_STAY_PLACE` (a place flag by its row's name: a `cycle` row, or `keep` for ever) or 0 (back whenever the
   room loads, as the game's enemies are), with `MODENEMY_OWN(n)` for its own bits. `MODPLACE_NOT_ENEMY` on its line
   when its death shouldn't count for the room's clear.
5. Run `scripts/check.sh`, then set its budget (about 10% above its size), and play-test it: every weapon and form
   (the sword, arrows of every kind, nuts, bombs, Goron, Zora, Deku, the Fierce Deity, the mod's items), behind the
   Stone Mask, with the Lens, a time stop, the gathering, in a room that clears when it dies, and coming back (or not)
   by its flag.

Rules: an enemy starts from `new-actor --kind enemy` and uses the general names for fighting (`src/mod_enemy.h`:
`ModHurt`, `ModHealth`, `ModStatus`, `ModStrike`, `ModSteer`, `ModWarn`...), never a boss's names for them
(`src/mod_boss_names.h`); its health is `ModHealth_InitEnemy`'s (damage, not blows, never held for a boss's cutscene),
its death `ModEnemy_Die` (the overlay kit `src/kit/mod_enemy.inc.c`, which its C file includes), its
staying dead a flag in its params (a place flag by its row's name), never a week event bit or a latch of its own. What
hit it is `hurt.source`, never the damage bits; a blow goes into its health before its element (`ModHealth_TakeHit`,
then `ModStatus_Apply`, as the template has it), so a nut's stun shows blue over the red flash of the nut's own point.
Everything from its own update, so a time stop freezes it; the gathering and a boss's `ModBoss_ClearEnemies` treat it as
the game's enemies, unless a fight claims it (`ModSpawns`). Many of them share the frame's colliders (50 AT, 60 AC, 50
OC; the rest dropped silently): a small enemy's body is one cylinder, and a pack's tactics are an actor that tells the
others (`ModActor_Find`). Link coming down on it is `ModLink_Stomped(play, &this->actor)` from its update (his contacts:
the template's comment), read that frame, its body an OC collider of the player type; a mini-boss's traits row has
`MOD_ACTOR_NO_STOMP` (never stomped, no bounce off it), which a boss's has by `new-actor` (how-it-works.md, "What Link
lands on and bumps").

Caught by: the templates' check (the enemy template, a file using every name of `mod_enemy.h` once, and a place line
with an enemy's params, compiled with GCC and IDO), `tools/check_places.py` (its line, and its params' drop, flag and
how: the kit's names, never a number), `tools/check_scenes.py` (the same params in a room's `Place`),
`tools/mod_flags.py --check` (a place flag in its params named by its row, its how never a number), the actor table
and traits checks, the size budget, and the play test's trial route (the trial's enemy fought in every trial build,
and "the trial's enemy: the kit": the Lens, a time stop, the Stone Mask, a Deku Nut's stun, a bomb's blast, a place flag
kept through a room entered again and cleared by the Song of Time, on two more of the template's in the fight room).

## A drop from a game enemy

One of the mod's items lying where an enemy of the game's fell (Takkuri brought down drops the charm): a DROP
line of the scene additions table, watched by the place module, and what it drops a row of the kit's pickup,
`En_Mod_Pickup` (`src/overlays/actors/ovl_En_Mod_Pickup/`: it hops as it lands, turns over the ground, drawn as the
item's icon; Link walking into it holds it up, the give kit's, and the quest its row names moves on).

1. The item first: a pouch item of the mod's ([A pouch item](#a-pouch-item)), with its "got it" box
   (`MOD_<NAME>_TEXT_GOT`).
2. `tools/kit.py new-place drop <SCENE_X> --entry ROOM:INDEX --item ITEM_MOD_<NAME> [--text MOD_<NAME>_TEXT_GOT]
   [--quest NAME:n] [--need-quest NAME:n] [--about "..."]` (or `--room N --actor ACTOR_X --pos x,y,z` typed by hand, an
   ADD line's enemy matched by its place): the line (`MODPLACE_DROP`, its enemy the room's entry at that place, what it
   drops `ACTOR_EN_MOD_PICKUP`), its condition `MODCOND_NOT_ITEM` with the item (never twice), and with `--need-quest`
   a quest's step from which it drops (`MOD_FLAG_QUEST`); the pickup's row (`EN_MOD_PICKUP_<NAME>` in its header, the
   line's params: the item, its box, and with `--quest` the step its taking moves the quest on to) and the item's
   header included there.
3. Run `scripts/check.sh`, and put it in the play test: the enemy beaten in its scene (its health 0, written, then the
   place watcher's latch on it waited for: `drop_latched`, `mm.Game.drop_watch`), gone (killed, written, then the
   watcher's spawn waited for: `drop_due_done`), the item where it fell, taken, and the quest moved on (the normal
   route's "Takkuri's drop"); a new kind of drop goes into the trial build too.

Rules: an enemy of the game's that drops one of the mod's items is a DROP line (`new-place drop`), what it drops a
row of the pickup's table, never a branch in the enemy, a spawn of the item by hand or a flag of its own for whether
it dropped. One line a scene; it watches that one enemy (its home the line's place), from the frame it's beaten
(health 0) while the condition holds, where it was last while it falls, and drops at its last place once it's gone: an
enemy that leaves unbeaten (Takkuri flying off with what he stole) drops nothing. The pickup waits for room in the
actors' heap (`ModBoss_RoomForActor`) and is never spawned past it; fallen where there's no floor it's lost, and the
next beating drops it again (the line still holds); Link already having the item, nothing lies there. Taking it is the
give kit's hold-up where Link can be held up (on his feet, no fight, a side cutscene free:
`ModEvent_CanStartCutscene`), at once where he can't; the quest moves on with `ModQuest_Advance` (only forward).
Everything from its own update, so a time stop freezes it.

Caught by: `tools/check_places.py` (its actor an enemy by its profile, `ACTOR_EN_MOD_PICKUP` what it drops, its params
a row of the pickup's by name and each row's name its place, its condition `MODCOND_NOT_ITEM` with the row's item,
one DROP line a scene; with the ROM, its enemy an entry of the room's at that place or an ADD line's), the templates'
check (a DROP line and a pickup row of the kit's), the size budget, the trial route's "a drop from a game enemy" (the
journal where a Keese of the trial's fell, under a trial quest's step) and the normal route's "Takkuri's drop".

## A person

Someone who talks: a greeting, a question with two or three answers, something given once, something asked to see,
rupees taken. It's an actor of the mod's on the conversation kit (`src/mod_talk.h`, its code the overlay kit
`src/kit/mod_talk.inc.c` the actor includes), placed by a line of the scene additions table.

1. `tools/kit.py new-actor <Prefix_Name> --kind npc [--about "..."]`: as an actor, from `tools/templates/npc.c.in`, a
   small whole person (it turns to Link and follows him with its head, blinks, talks: a greeting with three answers,
   a red rupee given once a cycle, its answer once it's given, anything shown it looked at, never taken; Tatl's hint
   on it), with
   its six texts and Tatl's hint written by new-text (stand-in words; the defines in its header), its gift's place flag
   (a `cycle` row, `MOD_PLACE_FLAG_<NAME>_GIVEN`), traits `0`, an 18 KB starting budget, and its model's generator,
   `tools/gen_<name>_model.py` (a stand-in villager, its `check_generated` line added).
2. Its conversation is its table, `sTalk`: a `ModTalkLine` a line, `{ what, { next... }, text, item, price, cond, flag
   }`, each going on to the lines `next` names (`MODTALK_DONE`: the end). SAY a box; ASK a question (`new-text
   --choices`; `next[choice]`, the first choice 0); IF a test (`cond`: a place in its `ModCond` list; a flag needed or
   one not, the time, the half-days, an item owned, a form); GIVE an item (a `GI_*`, held up with its fanfare once its
   box closes, the talk taken up again after; or `ITEM_MOD_*`, given at once with the small fanfare, and its next box
   says what it was, or held up by the give kit when the actor has one (`src/mod_give.h`: include `kit/mod_give.inc.c`
   before the conversation kit and set `this->talk.give = &this->give` after `ModTalk_Init`, then `ModGive_Draw` from
   its Draw: its box closed, Link held raising the item's icon, its line's `text` the "got it" box, `new-item`'s
   `MOD_<NAME>_TEXT_GOT`, or 0 for none, and the talk taken up again with the next box; set on `this->give` before it:
   `flags` `MODGIVE_OWN_LOOK`, the actor drawing what's held itself at `ModGive_HandsPos` as `ModGive_Lift` raises it,
   `MODGIVE_CAMERA` with `cam` a `ModBossCam` of its own for a two-shot (`MODGIVE_CAMERA_WIDE` twice as far back for
   something big, the third boss's head), `MODGIVE_FORM_POSE` for the form's own get-item pose (Deku Link's), `title` a
   title card (128 by 40, or 128 by 64 with `MODGIVE_TITLE_TALL`: the fire power's); a cutscene of its own that ends
   with the item given holds it up with `ModGive_BeginHeld` on its own hold, and one on the cutscene director with
   `MODGIVE_DIRECTOR` too, `cam` the director's `&cs.cam`, so its box holds the director's clock); if Link is free a
   moment without taking a game item, the conversation ends there, nothing given); TAKE (its question's box, then the
   game's item prompt: `item` shown goes to `next[0]` and is taken if it's used up, or with `MODTALK_ANY` any item
   shown, only looked at, never taken; anything else or none to `next[1]`); PAY (`price` rupees: `next[0]` paid,
   `next[1]` not enough; a gain the HUD is still counting out counts only up to the wallet's size); FLAG (`flag`: a
   place in its `ModFlag` list); EVENT (a step of its own: the box before ends in `EVENT`, `new-text --event`, and stays
   up; it acts while `ModTalk_Event(&this->talk)` says the step, and `ModTalk_Go(&this->talk)` goes on; after a plain
   box the game closes it on its last A and the step begins with no box up, for what the actor does once the talk is
   over: `ModTalk_Go` at once, `next[0]` the end, as the burned town's Salesman's dance); TEACH (`text` shown as a SAY,
   and song `item`, a `MOD_SONG_*`, taught as its box opens: `ModSong_Teach`, the melody on the ocarina and its place
   flag). It starts at the line it passes `ModTalk_Update`, past its IFs: the first line it comes to must be a box. A
   conversation the actor begins itself (a minigame's result: its won or its lost line; its offer an ASK whose yes is an
   EVENT that begins the `ModGame`) is `ModTalk_StartAt(&this->talk, play, &this->actor, line)`, its box opened by the
   actor as soon as Link's free of cutscenes and text, wherever he is (the game's minigame hosts call out from afar).
   One that calls Link over to say what it saw (the sword master's verdict on a stomp) is `ModTalk_Call(&this->talk,
   play, &this->actor, line)`: Player's own talk, taken up by Link himself within `MODTALK_RESUME_RANGE`, so he turns to
   it in a real talk. Call once he's free and on his feet (`ModLink_CanAct`); an offer he hasn't taken up in
   `MODTALK_RESUME_FRAMES` is given up, so keep what must be said (its line the talk's start meanwhile) until its box is
   up, and call again.
3. Its words: say them its way in `assets/text/mod_message_data.h` (four lines a box, each inside the box's width,
   which check.sh measures by the font's widths: `tools/textkit.py`; a
   question's choices are its box's last lines, one line each, the question in the lines before them, its last line
   ending in `\n`), more with `kit.py new-text`. Its
   model: make it who it is in its generator (body, head about its neck, eyes open, half shut, shut), and run it again.
4. Its saved state is its place flag (a `ModFlag` of kind `MOD_FLAG_SAVED`): `cycle` as the template's, or a `keep` row
   for a gift given once ever; a week event bit or a latch of its own, never.
5. Place it with `tools/kit.py new-place add <SCENE_X> --room N --actor ACTOR_<NAME> --pos x,y,z --rot 0,y,0` once
   `scripts/check.sh` has copied it into the decomp (`kit.py room` shows the room: where Link comes in, its actors).
   Run `scripts/check.sh`, set its budget, and play-test it: each answer, its gift (and a second time), an item shown
   and none, B through its boxes, and talking to it from Epona (it won't: on foot only).

Rules: a person starts from `new-actor --kind npc` and talks through `ModTalk` (`src/mod_talk.h`; the overlay kit
`src/kit/mod_talk.inc.c`, included once): its conversation a table of `ModTalkLine`s in its own data, its words
`new-text`'s (`--choices` for a question, `--event` for a box its actor goes on from, `--tatl-hint` for Tatl's hint,
`ModTatl_SetHint`), its saved state a place flag ([Saved state](#saved-state)). A conversation is a `ModTalk` table run
by `ModTalk_Update` from the actor's own update (a time stop freezes it: no offer in stopped time), never a text box's
answer read by hand: the kit reads each box before the game's own update can close it, and ends cleanly when a box
closes early or another text takes over. It offers to talk only while Link is free for it (`ModLink_CanAct`), never
mid-fight. An item Link shows is `ModTalk_Shown`'s (the mod's own asked of the item registry first, never through
Player's table, which refuses them); Player isn't touched. `ModTalk_End` in Destroy. A person a feature mustn't treat as
one is `MOD_ACTOR_NOT_PERSON` in its traits row. A person is stomped like an enemy (`ModLink_Stomped`, the template's
comment); one that must never be (the Happy Mask Salesman) has `MOD_ACTOR_NO_STOMP` in its row. One of a kind whose
hours take him to other scenes has `MOD_ACTOR_ONE_PERSON` in his row. Tatl on any actor: `ModTatl_SetHint`,
`ModTatl_Say`.

Caught by: the templates' check (the person template, and the kit on its own with every name of `mod_talk.h` used
once, read from the header, compiled with GCC and IDO), `tools/check_mod.py` (its texts, its choice box's lines), `tools/mod_flags.py
--check` (its place flag), `tools/check_places.py` (its line), the actor table and traits checks, the size budget; and
the trial's person in every trial build's play test.

## A game person's talk

What the mod says for a person of the game's: a line when Link has one of the mod's items (a reaction: [A pouch
item](#a-pouch-item)), a squashed person's filler, or a whole conversation of the mod's said first or instead of theirs.
None of it is a line of the person's own: Player's one line (`Player_ActionHandler_Talk`) asks the dispatcher's
`onTalk` point as Link takes the person's offer, and the first row that claims it has a voice (`ovl_En_Voice`, an
invisible person of the mod's at the person's focus, on the conversation kit) say it
([how-it-works.md](how-it-works.md), "A game person's talk").

1. `tools/kit.py new-voice <NAME> --for ACTOR_X [--then-theirs] [--when ModX_Query] [--say "..."] [--about "..."]`:
   its line at the end of `src/mod_voices.def` (`MODVOICE_<NAME>`, append only: its place is its id), its table in
   `ovl_En_Voice/voices.inc.c` from `tools/templates/voice_table.c.in` (`sVoice<NAME>Lines`, `_Conds`, `_Flags`: its
   box once a cycle, then the end, or with `--then-theirs` the person's own talk), its text
   (`MOD_VOICE_TEXT_<NAME>_1`, new-text's, in `src/mod_voice.h`) and its "said" flag (a `cycle` place flag row). Its
   person is a person of the game's (never one of the mod's own, which talk through `ModTalk` themselves, nor one whose
   traits row says `NOT_PERSON`); `--when` a query of a module's, `s32 Fn(struct PlayState* play)`, that must hold too.
2. Its table is any of the conversation kit's lines ([A person](#a-person)); its one EVENT is `MODVOICE_STEP_THEIRS`
   (Link handed back to the person after it). Its words: its box in `assets/text/mod_message_data.h`, more with
   `new-text`.
3. A person that can't offer itself (frozen, held, squashed) is talked to through `ModVoice_Stand(play, person, &say)`,
   asked every frame from whoever keeps it so: a voice stands at it offering for it (one at a time, the nearest).
4. Put it in the trial build with a step in `ROUTES["trial"]`, and run `scripts/check.sh`.

Rules: what the mod says for a person of the game's is a row of the `onTalk` point (the squash's, the item registry's
reactions, the voices' tables, in that order: the first claim wins), said by a voice, never a line of the patch in the
person's actor or a test of `talkActor` there. A talk is taken only when nothing of the game's depends on it
(`ModVoice_MayTake`: Link's own A on the person's own offer, never a cutscene offer, an item shown, a person calling
out, Tatl, a fight, a time stop or a scene change); with no claim, or no room for the voice, the person's own talk goes
on. The person's fields are changed only as the kit's owned changes (its stillness while a voice speaks, a standing
voice's hold on its attention, the hand-back's auto-accepted offer), each put back. What notes or leaves alone whom
Link talks to asks `ModVoice_Person(player->talkActor)` (the voice's person), never the voice. A "said once" line's
flag is a place flag, a week event row or a module's RAM bit (`MOD_FLAG_RAM`), never a latch of its own.

Caught by: `tools/check_voices.py` (the onTalk rows' order, each voice's line and table, its person, its `when`, its
EVENT steps, the reactions' lines, the old hook's names gone), `tools/check_hooks.py` (Player's handler adds only
`ModHooks_TalkStart`, no game actor names the item registry), the templates' check (a table of each kind, compiled in
the voice), and the trial's bean seller in every trial build's play test.

## A game person remade

A person of the game's whose whole life is the mod's (a new talk, a new story), standing in the person's place: an
actor of the mod's on the conversation kit with the game's body.

1. `tools/kit.py new-actor <Prefix_Name> --kind npc --remake ACTOR_X [--about "..."]`: a person from
   `tools/templates/npc.c.in`, its body the vanilla actor's (the skeleton and first animation of its `SkelAnime_Init*`
   call, an implied `--body`), its category (a person's: `ACTORCAT_NPC`), flags, cylinder, scale, focus (its
   `Actor_SetFocus`, or its `focus.pos.y` raised by hand), mass (its `CollisionCheckInfoInit`'s, so Link can't shove a
   person the game made immovable) and traits row read from the vanilla actor's file, and a `// Mod: remakes ACTOR_X`
   line.
2. Put it in the person's place: `tools/kit.py new-place replace <SCENE_X> --entry ROOM:INDEX --new-actor
   ACTOR_<NAME>` (or `--room N --actor ACTOR_X --pos x,y,z` typed by hand), with the line's condition for when it's
   there. Where the line holds, `ModPlace_Is(actor, ACTOR_X)` is true for it: a reaction or a voice for ACTOR_X is said
   to it too.
3. Its conversation, words and saved state are [A person](#a-person)'s.
4. What the person says in the game by day, form or mask, the remake says too, as his own line by name: `tools/kit.py
   new-game-text <NAME> --actor ACTOR_X --id 0xNNNN [--count N] --about "..."` adds a line to
   `src/mod_game_texts.def` (`MOD_GAME_TEXT_<NAME>`, `src/mod_game_text.h`: its first message, the id as the actor's
   own source names it, and the `count` that follow it; with your ROM extracted, each one box run that ends there,
   printed as numbers only), its comment saying what picks one of it (`tools/kit.py list game-texts` shows them). The
   remake picks one every frame no conversation is on, before `ModTalk_Update` (`ModTalk_Pick(&this->talk,
   MOD_GAME_TEXT_<NAME> + ...)`: plus the day, the form, the mask, as its comment says), and a SAY or ASK line whose
   text is `MODTALK_TEXT_PICKED` shows it (the sword master's `TALK_GREET_ONLY`).
5. A pose his animations lack (a bow, a nod) is a turn layer on his own animation: `#define MODSKEL_TURNS` before the
   skeleton kit's include, a `ModSkelTurn` table in his struct handed over once with `ModSkel_Turns` in Init, its
   turns eased from his update (the sword master's bow; En_Mera_Osn's head), never an animation of the game's skeleton
   made from its rest turns.

Rules: a game person given a life of the mod's is a remake in its place, never a line of the patch in the person's
actor; `tools/kit.py list remakes` shows them. What the game's person says, his remake says by name: a line of
`src/mod_game_texts.def` shown by a `MODTALK_TEXT_PICKED` line (a SAY or ASK; a GIVE's and a TAKE's boxes are the
mod's), never a game message by number in the mod's code and never its words in the repo (they're read from the
player's own ROM); a line picked so is one box run that ends there (no next message in its header, no choice), since
the talk kit goes on from it.

Caught by: `tools/check_places.py` (a remake remakes an actor of the game's, and a REPLACE line puts it in its place),
`tools/check_game_text_ids.py` (each game text's actor one of the game's and its first id named by that actor's source,
no C file of the mod's naming a game message by number; with the ROM, every id of it a game message, one box run that
ends there), the templates' check (a remake of the bean seller, and every name of `src/mod_talk.h`, compiled), and the
trial's remake in every trial build's play test (the bean seller's own line by name, then the remake's greeting).

## A person with hours

Someone who's somewhere different at each hour of the three days: at home in the morning, walking a path in the
afternoon, at the market in the evening, gone at night. It's a person ([A person](#a-person)) with a schedule
(`src/mod_schedule.h`, its code the overlay kit `src/kit/mod_schedule.inc.c`).

1. `tools/kit.py new-actor <Prefix_Name> --kind npc --schedule [--shop] [--about "..."]`: a person whose hours are a
   table, `sHours` (stand-ins: the morning at home, the afternoon walking 200 to its left then 330 ahead, the evening at
   the walk's end, away after midnight), its paths `sPaths`, and a starting budget 4 KB larger.
2. Its hours: a `ModScheduleLine` a stretch of time, `{ days, from, to, scene, room, doing, path, cond }`; the first
   line that holds is where it is, and none, it's away (not drawn, no lock-on, no talk). `days`: `MODSCHEDULE_DAY_1`,
   `_2`, `_3` together, or `MODSCHEDULE_EVERY_DAY` (a day turns at 6:00: the night after day 1 is day 1's). `from`,
   `to`: `CLOCK_TIME(h, m)`, across midnight when `to` is the smaller. `scene`: `SCENE_*`, or `MODSCHEDULE_ANY_SCENE`.
   `room`: the instance placed in that room, or `MODSCHEDULE_ANY_ROOM`. `doing`: a number of its own (the template's
   stand, walk and sell) that its code reads with `ModSchedule_Doing`. `path`: a place in `sPaths` (a walk of two or
   more points, from its start at `from` to its end at `to`; one point, a spot) or `MODSCHEDULE_HOME`. `cond`: a place
   in its `ModCond` list, `sConds` (a flag, an item, a form: the list Init gives `ModSchedule_Init`, the conversation's
   own) or `MODSCHEDULE_ALWAYS`.
3. Its paths: `MODPATH(points)` (its own `Vec3s` points in the world), `MODPATH_FROM_HOME(points)` (from where its
   place line puts it and turned with it: x to its left, z ahead; the template's, so it walks the same wherever it's
   placed) or `MODPATH_SCENE(n)` (the scene's own path n: `tools/kit.py room SCENE_X` prints a scene's, numbers only, to
   use by number and never copy; a scene of the mod's own has its description's `ScenePath`s). It walks straight from
   point to point at an even pace, so give a corner a point of its own, every point on a floor.
4. Place it with a place line ([A person](#a-person), step 5), for every half-day: its hours decide when it's there. A
   person in two scenes (or rooms) is placed in each, with the same table: each instance holds only its own scene's
   lines (and room's).
5. Run `scripts/check.sh`, then play-test it at each hour: the Song of Double Time takes the clock on (it's where the
   clock says at once), the Inverted Song of Time slows its walk; talk to it walking (it stops: time doesn't move while
   a box is up); a time stop and a boss fight hold it still with the clock.

Rules: a person's hours (where it is through the three days) are a `ModSchedule` table (`src/mod_schedule.h`, the
overlay kit `src/kit/mod_schedule.inc.c`; `new-actor --kind npc --schedule`), its walks `ModPath`s (its own points, or
the scene's own, `MODPATH_SCENE(n)`: a scene of the mod's own's `scenekit.ScenePath`). Where it is comes from its table
and the clock, every frame, from its own update (`ModSchedule_Place`, before it moves), hidden by the kit while no line
holds: nothing saved, never a timer, latch or saved bit of its own (the clock stops and jumps). Away it does
nothing but wait (`ModSchedule_Here`): no talk (`ModTalk_End` if one was on), no collision. What it says can depend on
its hours (the line it's on, `ModSchedule_Line`, chooses its conversation's start). An actor asking where someone is
asks `ModSchedule_Now`.

Caught by: the templates' check (the template with hours, and the kit on its own with every name of
`mod_schedule.h` used once), `tools/check_scenes.py` (a scene's paths: each point over a floor, the linked list read
back), and the trial's shopkeeper in every trial build's play test (where its hours put it at 15:00 and 20:00, away at
1:00).

## A shopkeeper

Someone who sells things across a counter for rupees, the game's items and the mod's own. It's a person ([A
person](#a-person)) with a shop (`src/mod_shop.h`, its code the overlay kit `src/kit/mod_shop.inc.c`, after the
conversation kit), with hours or without.

1. `tools/kit.py new-actor <Prefix_Name> --kind npc --shop [--schedule] [--about "..."]`: a shopkeeper (a red potion,
   ten arrows, a piece of heart sold once ever), with a shopkeeper's texts written by new-text instead of a person's
   (its welcome, each item's box, "you can't carry it", "not enough", thanks, sold out, closed, Tatl's hint), its
   place flag for what it sells once ever (a `keep` row, `MOD_PLACE_FLAG_<NAME>_SOLD`) and a starting budget 4 KB
   larger.
2. Its stock, `sStock`: a `ModShopItem` an item, `{ item, price, text, once, cond, object, drawId }` (at most
   `MODSHOP_STOCK_MAX`, 8). `item`: a `GI_*` (held up with its fanfare and its own text) or one of the mod's
   (`ITEM_MOD_*`: held up by the give kit, `src/mod_give.h`, which `--shop` includes, then its thanks). `text`: its box, `tools/kit.py new-text MOD_<NAME>_TEXT_<ITEM> "Name: N Rupees."
   --choices "I'll buy it" "Something else" "No thanks" --header <its header>` (those three, in that order; a box of
   description before it is fine). `once`: a place in its `ModFlag` list (a place flag: `keep`, sold once ever; `cycle`,
   once a cycle) or `MODSHOP_NONE`. `cond`: a place in its `ModCond` list, `sConds` (on offer only while it holds: the
   template's has one, not the final hours; Init gives the list to the shop, the conversation and the hours) or
   `MODSHOP_NONE`. `object`, `drawId`: its get-item model on the counter, the `OBJECT_GI_*` and `GID_*` of its `GI_*`'s
   line in the game's get-item table (`z_player.c`'s `sGetItemTable`, which `tools/check_shops.py` compares them with),
   or `0, GID_NONE` for none; one of the mod's: `0, GID_NONE`, its icon shown. A mask or anything Link keeps one of is
   sold once; ammunition, bottles' contents and rupees ask for room themselves.
3. Its counter: a solid piece of the kit's in front of it (two `MOD_SOLID_BLOCK`s side by side, sunk 20 into the floor,
   a line each: `tools/kit.py new-place add SCENE_X --room N --actor ACTOR_OBJ_MOD_SOLID --params
   "MODSOLID_PARAMS(MOD_SOLID_BLOCK, 0, 0)" --pos x,y,z --rot 0,y,0 --about "..."`, in the shopkeeper's room, `y` 20
   below the floor, turned as its line is), its middle `<NAME>_COUNTER_AHEAD` (70) in front of where the shopkeeper's
   line puts it and its top `<NAME>_COUNTER_TOP` (40) up: the items on offer stand there in a row. It talks from
   `<NAME>_TALK_RANGE` (150).
4. With hours, it sells only while its line's `doing` is its "selling" (the template's morning), and says it's closed
   anywhere else; without, always.
5. Run `scripts/check.sh` and play-test it: each item bought (rupees down, the item in hand), refused (a full quiver,
   no empty bottle, one of the mod's items a second time), not enough rupees, something sold once gone from the counter
   and its box, every item's model or icon on the counter.

Rules: a shop is the shop kit's lines in its shopkeeper's conversation (`src/mod_shop.h`, the overlay kit
`src/kit/mod_shop.inc.c`; `--shop`), its stock a `ModShopItem` table (the game's items, `GI_*` with their get-item
table's model, and the mod's with none), each item's box a three-choice box: `ModShop_Init` fills its lines in the
person's own table, and `ModShop_Update` before `ModTalk_Update` every frame says where each answer goes. Never the
game's shelf shops, a cursor or a table of the game's (`EnGirlA`'s is the game's own). Rupees are taken with its `PAY`
line (the accumulator counted), the item given with its `GIVE` (a mod item through the item registry); what's sold once
is a place flag, never a latch of its own ([Saved state](#saved-state)). The game's objects for its counter are asked
for (`ModObject_Request`), never loaded by hand.

Caught by: the templates' check (the shopkeeper template, and the kit on its own with every name of `mod_shop.h` used
once), `tools/check_shops.py` (each item's box a three-choice box, a game item's model the get-item table's),
`tools/check_mod.py` (its texts, and each choice box's lines), `tools/mod_flags.py --check` (its place flag),
`tools/check_places.py` (its line and its counter's), the size budget; and the trial's shopkeeper in every trial build's
play test (a red potion and the mod's keys bought, the arrows refused).

## A solid piece

Something Link stands on or walks into, in a room of the game's: a platform (still, moving, turning, one that drops
away), a gate that rises on a switch, a wall, a bridge plank, a block, a floor switch or a crystal switch, a small
chamber set into an area. It's a line of `src/mod_solids.def`, run by the kit's overlay `ovl_Obj_Mod_Solid`
(`src/mod_solid.h`; [how-it-works.md](how-it-works.md), "Solid pieces"), placed by a line of the scene additions table.

1. `tools/kit.py list solids` shows the pieces there are and their shapes. A new one: `tools/kit.py new-solid <NAME>
   --does still|move|turn|rise|floor_switch|heavy_switch|crystal|fall [--shape Shape] [--speed N] [--travel x,y,z]
   [--about "..."]` writes its line (`MOD_SOLID_<NAME>`: its far end, `travel`, is in world units in its own frame, x
   to its right, y up, z ahead) and, for a new shape, a stand-in (a stone block) in `tools/gen_solid_pieces.py`.
2. A new shape is a function in the generator's `SHAPES`, on `tools/modelkit.py`: its model's parts in colours (a part
   with no colour is drawn in the piece's own: a crystal's) and its collision's parts with surface presets
   (`modelkit.SURFACES`: `stone`, `wood`, `plank`, `grass`, `dirt`, `ice`, `hookable`, `climbable`, `void`, `hot`,
   `snow`, `sand`, `no_horse`, `screen`; two joined with `+`; `tools/kit.py room SCENE_X --surfaces` shows which a game
   scene's own surfaces are), from the same faces or a simpler hull, at most 64 polygons; model units are world
   units x 10. An invisible wall (Link kept to one side of a room, a person's back room out of reach) is the `Screen`
   shape: no model, a box 400 wide, 190 tall and 2 thick of the `screen` preset (the camera and projectiles pass it,
   Link and actors stop), its line's own (`new-solid <NAME> --does still --shape Screen`); Link stops his wall radius
   short of it (14 for Deku and Human Link, up to 27 for the Fierce Deity). Run `tools/gen_solid_pieces.py` (it
   writes the overlay's `solid_pieces.inc.c`), and look at it with `tools/preview_model.py`.
3. Place it with `tools/kit.py new-place add <SCENE_X> --room N --actor ACTOR_OBJ_MOD_SOLID --params
   "MODSOLID_PARAMS(MOD_SOLID_<NAME>, flag, variant)" --pos x,y,z --rot 0,y,0`: its flag a switch flag the scene's actors
   don't name (`kit.py room SCENE_X --flags`; `new-place` says when they do), or a place flag (`MODSOLID_PLACE_FLAG` and a `MOD_PLACE_FLAG_*` row), a gate and its switch
   sharing one; its variant `0`, or `MODSOLID_HOLD` (a floor switch held only while pressed, a crystal that toggles: its switch flag or its place flag),
   `MODSOLID_INVERT` (a gate risen until its flag is set), `MODSOLID_ON_FLAG` (a platform that moves only once its
   flag is set). The line:

   ```c
   { MODPLACE_ADD, 2, 0, 0, ACTOR_OBJ_MOD_SOLID, 0, MODSOLID_PARAMS(MOD_SOLID_GATE, 0x10, 0), GAMEPLAY_KEEP,
     { 120, 0, -340 }, { 0, 90, 0 }, { 0, 0, 0 }, 0,
     { SCENE_X, 0, 0, 0, 0, 0, 0, { MOD_FLAG_NONE, 0 }, { MOD_FLAG_NONE, 0 }, 0, 0, 0, 0, 0 } },
   ```

4. A piece with a behaviour of its own (a seesaw, a platform on a path): `tools/kit.py new-actor <Prefix_Name> --kind
   solid`, from `tools/templates/solid.c.in`: its own shape in the generator (written to its own file with `--shape`,
   and checked), its collision put on from its update through `ModSolid_Attach`, never from Init (off and on again while
   it's attached, a piece fallen away and back: `ModSolid_Enable`), its flag cleared with `ModFlag_Clear`.
5. Run `scripts/check.sh`, and play-test it in its room: on it, in a time stop on it, as Deku (no switch) and Goron
   (the heavy one), at every half-day, after a void-out and a game over. The trial's Field has every line of
   `src/mod_solids.def` and each variant as a gallery (`tools/kit.py`'s `TRIAL_GALLERY`, there while the field's
   switch flag `TRIAL_GALLERY_FLAG` is set), played by the trial route's "solid pieces" step: a new line or variant goes
   into it, and its behaviour into the step.

Rules: something Link stands on or walks into (a platform, a gate, a wall, a bridge, a block, a floor or crystal
switch, a small chamber) is a solid piece: a line of `src/mod_solids.def` (`new-solid`) run by the kit's overlay, or an
actor of its own (`new-actor --kind solid`), its model and collision a shape of `tools/gen_solid_pieces.py`
(`modelkit.collision`, surface presets), placed with a place line (an ADD of `ACTOR_OBJ_MOD_SOLID`,
`MODSOLID_PARAMS`), never collision written by hand or a vanilla room's own changed. Its collision goes on only
through `ModSolid_Attach` from its update (turned off and on again while it's attached with `ModSolid_Enable`) (the
scene's solid actors share 50 slots, 544 polygons and 512 vertices, and the game stops past them): a piece that
doesn't fit is refused, not crashed, so a crowded room may have none of it (`tools/kit.py room SCENE_X` prints each
room's solid actors as an estimate against the budget; play-test each line); a shape is at most 64 polygons. Asked from
its update (a place line's piece comes before the room's own actors), and drawn only once it's solid. Everything from
its own update, so a time stop freezes it with Link on it. Its flag is a switch flag or a place flag, never a latch of
its own. Link landing on its top or hitting its underside as he rises is `ModLink_Stomped(play, &this->dyna.actor)`
and `ModLink_Bumped` (his contacts, `solid` set: the template's comment), read the frame after, since a solid updates
before Player; a thing lying flat on the floor that must be stomped (a blade laid down) is a solid, never a low body,
which he'd land past (how-it-works.md, "What Link lands on and bumps"). An invisible wall is the `Screen` shape, never
Link's position held or pushed back by hand. A walk-in loading zone is the threshold, `MOD_SOLID_THRESHOLD` (a flush
pad whose top names exit 0x12,
the one index no floor or actor of the game's scenes names; `tools/kit.py room SCENE_X` lists the scene's free
indices): first its exit, `tools/kit.py new-place exit SCENE_X --new --to SCENE,spawn` (`MODPLACE_NEW_EXIT`; into
a scene of the mod's that leads back, with `--pos` and `--rot`, the spot beside the pad Link comes back to, facing
away from it: `MODPLACE_WAY_BACK`, on by itself), then the pad's ADD, under the same condition or with the exit's
unconditional. One a scene (one index); none in Goron Village, the Goron race or the Deku King's chamber (Player
takes no floor exit that high there), and the room kit's seal (`MOD_SEAL_EXITS`, a boss's `MODBOSS_SEAL_EXITS`) clears only the scene's own
floors' exits: keep it out of a boss's room. Any other exit of a floor stays the ROM's: never a vanilla floor
changed.

Caught by: the generated-files check (`solid_pieces.inc.c` from `tools/gen_solid_pieces.py`, which fails on a line
naming a shape it hasn't got, and on a shape past 64 polygons, a vertex past 13 bits or a triangle with no area), the
overlay's compile (each line's `sSolid<Shape>Col`), `tools/check_places.py` (its params name a line, a switch flag or
a place flag's row; a threshold's ADD with its scene's NEW_EXIT line, under its condition, the index 0x12, and with the
ROM no floor or actor of the scene naming it, the way back's spot on flat, dry floor), `tools/check_scenes.py` (a
threshold's WAY_BACK exit a way into a scene that leads back), the templates' check (the solid template and a place
line putting a piece in), the size budget,
and the trial route's "solid pieces" step (every piece attached within the scene's solid budget, then each one's
behaviour on Link: carried, turned, dropped, stopped, switches by form, the crystal by a sword's blow, frozen by The
World), and its "the threshold" step (Link onto the trial's threshold in South Clock Town, into the Trial Hall by its
floor, and out by the hall's way back to the spot beside it).

## Water that rises and falls

Water whose level moves: a basin that drains and fills, a flooded hall lowered, two pools on one flag, one filling as
the other drains (the Sunken Spire's trial hall, the Drowned Bell's). It's the kit's actor `ovl_Obj_Mod_Water`
(`z_obj_mod_water.h`) over one of the scene's water boxes: it moves that box's surface (its `minPos.y`, which the game
reads wherever it asks for water: swimming, diving, wading, an enemy's) between two levels on a switch flag, a little
each frame, and draws the surface there (its ripples `tools/gen_mod_water_texture.py`'s).

1. The water box: in a scene of the mod's own, a `scenekit.Water` of its description over the whole basin, its room
   the room's (a box reaches all the way down: only its surface counts). The scene's own model draws no surface over
   it: the actor's is the surface.
2. The actor, put over the box (its x and z inside it) at its low level, its params `OBJ_MOD_WATER_PARAMS(flag, rise,
   more)`: the switch flag it follows (set: its high level), how far its high level is over its low (a multiple of
   `OBJ_MOD_WATER_RISE_UNIT`, at most 63 of them), and `OBJ_MOD_WATER_LOW_ON_FLAG` (its flag set is its low level: two
   waters on one flag, one filling as the other drains) and `OBJ_MOD_WATER_BELL` (the Drowned Bell's toll turns its
   flag over). A scene description writes them with its `mod_water(...)` (`tools/scenes/mod_depths_ruins.py`).
3. What moves it: whatever sets its flag (a floor switch, an event, a crystal). An actor that turns it over (the bell's
   toll) asks with `OBJ_MOD_WATER_TURN(water)`, and the water sets or clears its flag in its own next update; every
   water on one flag asked in one frame turns it the same way, so it turns once.
4. Its levels: Link swimming climbs out only onto a ledge no more than 50 over him (Player's `ageProperties`), and he
   floats 34 under a surface, so a full basin's surface is 16 or less under the floor beside it (the Spire's are 10). A
   drained basin's low level is under its own floor. A walk down into a basin and up out of it is a ramp (Link hangs
   from a third ledge in a row instead of climbing it), at most about 30 degrees.
5. Run `scripts/check.sh`, and play-test it: the actor's level and the game's own water box (`Game.water_boxes()`)
   both at its flag's level, Link walking the drained floor, swimming the full basin and climbing out onto its ledge.

Rules: a water box's surface is moved only by `Obj_Mod_Water`, never written by another actor, and its flag is set
only by the water itself (asked with `OBJ_MOD_WATER_TURN`) or by what sets a switch flag. Its level isn't saved, its
flag is: it's at its flag's level from the room's first frame. Everything from its own update, so a time stop freezes it
mid-rise.

Caught by: the generated-files check (its texture), the size budget, the flags' test (its flag read from its params,
`OBJ_MOD_WATER_GET_SWITCH_FLAG`: every actor calling `Flags_*Switch` is decoded), `tools/check_scenes.py` (the scene's
water boxes), and the play test's "the Drowned Bell" step (both basins turned over, walked, swum and climbed out of).

## Ice that melts

Ice the player melts with fire: a wall of it choking a way, a frozen fall down a wall over a dry pit, a block with
something frozen inside it (a person, an enemy, a torch, a push block), all melted by a Fire Arrow's blow (a Fire
Arrow, the Ember Censer's gout) and gone, a switch flag set (the Frozen Watch's trial hall). It's the kit's solid actor
`ovl_Obj_Mod_Ice` (`z_obj_mod_ice.h`), its shapes `tools/gen_solid_pieces.py`'s `ObjModIce`, `ObjModIceEncase` and
`ObjModIceFalls`, drawn see-through (a shape made with `see_through=True` is drawn with `LIT_XLU`, its alpha the actor's
environment colour's: an actor's shapes are all see-through or none).

1. Put it with its params `OBJ_MOD_ICE_PARAMS(kind, flag)`: `OBJ_MOD_ICE_WALL`, `_ENCASE` or `_FALLS`, and the switch
   flag it sets as it's gone (`OBJ_MOD_ICE_NO_FLAG`, 0x7F: none, and it's back whenever the room is). With its flag
   set it's gone from the start. A scene description writes them with its `mod_ice(kind, flag)`
   (`tools/scenes/mod_depths_ruins.py`).
2. What it opens answers its flag: a portcullis, a gate, a rising plank, the kit's water (a frozen fall's flag is the
   flag of the `Obj_Mod_Water` in the pit under it: melted, the water it held fills the pit).
3. A block (`ENCASE`) put at the same place as what's frozen in it takes the nearest actor inside it as it's first
   solid with the kit's hold (`ModActor_Take`, `MOD_ACTOR_HOLD_ICE`), so its update doesn't run until the ice is gone:
   a frozen torch takes no flame until it's thawed (thawed first, then lit), a frozen enemy doesn't fight, a frozen
   person doesn't talk.
4. Run `scripts/check.sh`, and play-test it: the ice in play, what it holds held (`Game.holds()`), struck by fire and
   gone, its flag set, what it held let go and what its flag opens open.

Rules: only fire melts it (its cylinder takes `DMG_FIRE_ARROW` and nothing else); its flag is set only as it's gone; it
lets go only of what it holds itself (never `ModActor_ReleaseAll`, which would let go of every ice's). Everything from
its own update, so a time stop freezes it mid-melt.

Caught by: the generated-files check (its shapes), the size budget, the flags' test (`OBJ_MOD_ICE_GET_SWITCH_FLAG`),
and the play test's "the Ember Censer" step (its gate, its falls, its torches thawed then lit, its sentry).

## Things a shock wakes

Dead machines the player wakes with a shock: a copper coil that sets a switch flag, a row of iron posts a burst runs
along, a gear lift that carries whatever stands on it (the Sanctum's trial hall). It's the kit's solid actor
`ovl_Obj_Mod_Shock` (`z_obj_mod_shock.h`), its shapes `tools/gen_solid_pieces.py`'s `ObjModShockCoil`,
`ObjModShockPost` and `ObjModShockLift`; a shock is `src/mod_shock.h`'s: a blow with `MOD_SHOCK_DMG` (the Zora's
barrier's damage flag, so his barrier is a shock too), `MOD_SHOCK_OF(elem)` reading it as a jolt or a burst. The
Soulstring's spirit gives them; the Hollow's Eye boss can, later.

1. Put it with its params `OBJ_MOD_SHOCK_PARAMS(kind, flag, more)`: `OBJ_MOD_SHOCK_COIL` (`more`: the switch flag it
   needs set before it wakes, `OBJ_MOD_SHOCK_NO_FLAG` none), `_POST` (`more`: its place in its row, 0 first; a burst
   at the first passes along every post on its flag in order, and the last sets the flag) or `_LIFT` (`more`: its rise
   in tens; each shock turns it over, up or down, and it puts its flag to where it ends). A scene description writes
   them with its `mod_shock(kind, flag, more)` (`tools/scenes/mod_depths_ruins.py`).
2. What it opens answers its flag: a portcullis, a gate, a rising plank.
3. Run `scripts/check.sh`, and play-test it: struck by a shock, its flag set, what its flag opens open.

Rules: only a shock wakes it (its cylinder takes `MOD_SHOCK_DMG` and nothing else); a post wakes only to a burst
(`MOD_SHOCK_BURST`); everything from its own update, so a time stop freezes it mid-run.

Caught by: the generated-files check (its shapes), the size budget, and the play test's "the Soulstring" step (the
grating's coil, the lift, the posts' run, the far coil that needs the plinth's switch).

Two more pieces came with it. The camera kit (`src/kit/mod_cam_follow.inc.c`, an overlay kit): `ModCam_Follow(play,
actor)` gives the main camera to an actor (`NULL` gives it back to Link) and `ModCam_Following` asks; the only place
`Camera_SetFocalActor` is called (`check_kit_calls.py`). And the actor trait `MOD_ACTOR_SPIRIT_PASSES`: a dyna actor
with it (a portcullis, a grating) lets the Soulstring's spirit through its collision, never a list of ids.

## A new room

A room of the mod's own, a scene of its own: a chamber, a shrine, a small cave, a dungeon of several rooms with doors,
halls and shutters between them, or a place outdoors under the game's sky, reached through a door the scene additions
table puts in a room of the game's (or the grotto holes a GROTTO line sends there, as the caverns is), and left the way
Link came in. It's a line of `src/mod_scenes.def` and a description
the generator writes its files from ([how-it-works.md](how-it-works.md), "Scenes of the mod's own").

1. `tools/kit.py list scenes` shows the mod's scenes (seven at most: the save keeps flags for 120 scene ids). A new one:
   `tools/kit.py new-scene <name> [--title "Its Name"] [--rooms N] [--dungeon] [--outdoor] [--region R] [--about
   "..."]` writes its line (`mod_<name>`, the next scene id from 0x71 and entrance scene from 0x6E, `SCENE_MOD_<NAME>`
   and `ENTR_SCENE_MOD_<NAME>`), its description `tools/scenes/mod_<name>.py` from `tools/templates/scene.py.in`
   (stand-in stone halls in a row, the first with a passage out, doors between them; with `--dungeon` a dungeon's
   rooms, its sub-keep and shutters; with `--outdoor` no ceilings, the game's sky and its light through the day; with
   `--region CLOCK_TOWN` (or any of `scenekit.REGIONS`) the world map's region), its files in `src/scenes/mod_<name>/`
   (the scene's and one a room) and their `check_generated` lines, the entrances, the regions
   (`src/mod_scene_regions.h`) and `spec/mod_scenes.inc`, and with `--title` its title card's message
   (`MOD_SCENE_TEXT_<NAME>_TITLE`, `src/mod_scene_titles.h`).
2. Make the room in its description, on `tools/modelkit.py` and `tools/scenekit.py`: its model's faces in colours
   (drawn unlit, its `Light` baked in; a face is convex and faces the way it's wound: `rect(axis, at, a, b, facing)`),
   its collision's faces with surface presets (`modelkit.SURFACES`), the floor that's its way out a part of its own
   with `{"exit": 1}`, deep enough that Link, walking in from his spawn, never steps on it; Link's `Spawn` (where,
   facing which way: yaw 0 faces +z; start mode E walks him 120 units in; a name, `Spawn(..., name="CENTRE")`, for a
   place line's `--to MOD_<SCENE>,CENTRE`), the spots a part's actor or the play test walks him to (`Scene(...,
   landmarks=[Landmark("CENTRE_WAY_UP", pos, room, "the way up")]`, on a floor of their room's: `Scene.check`), written
   to `src/mod_scene_names.h` as `MOD_<SCENE>_LANDMARK_<NAME>_X/_Y/_Z/_ROOM`; its actors (`Place`: an actor, its place,
   rotation in degrees, params, half-days) and the objects they need; its light, music (`NA_BGM_*`, one of the mod's
   too) and each room's camera (look first at a game scene of the kind you're making with `tools/kit.py room SCENE_X
   --header`: its music and ambience, sky, light settings, each room's type, echo and time speed, its cameras, numbers
   only; `tools/kit.py room --find ACTOR_X` for where the game places an actor you put in and its params). World
   units; a room of a few hundred units a side and a few hundred polygons is far
   within its budgets. Then `tools/kit.py scene-files mod_<name>` writes its files again (a room's file and its
   `check_generated` line when there's one more, a room's taken away when there's one less).
3. Several rooms: each a `Room` of its own faces (a room is drawn only while it's loaded), joined by the ways between
   them, `Door(kind, pos, yaw, (room behind, room it faces), lock=None)`: a `door` (the game's wooden door), a
   `shutter` (a dungeon's sliding door; `lock="clear"` bars it from the room it faces until that room is cleared, a
   switch flag until the flag's set: one-sided, as the game's), a door or a shutter locked by a small key
   (`lock={"key": n}`: En_Door's chained door, Door_Shutter's key-locked one, each taking one key as it's opened and
   switch flag `n` keeping it open from then on), a `boss` door (Door_Shutter's, always `lock={"key": n}`: opened by
   the boss key, which it keeps, only from the room it faces; its object, `OBJECT_BDOOR`, put by the generator at the
   head of both its rooms' lists, where a room change keeps it: `WAY_OBJECTS`), a `hall` (a dark loading hall: put it
   across a corridor, whose walls and ceiling hide the rest of its black plane, wider than a doorway; the room ahead is
   the current room only once Link is 150 past its middle, the room behind still is between its middle and there), an
   `opening` (no door: the room ahead loads 100 units out) or a `hole` down to the room below. It stands on the line
   between its rooms' floors, each side's floor its own room's; a door's and a shutter's doorway (`DOORWAYS`, its
   model's size: 60 by 100 for a door, 80 by 110 for a shutter, 120 by 160 for a boss door) is left open in both
   walls on its plane, and the
   generator walls it as the closed door (`tools/check_scenes.py` refuses a gap of another size). Write both rooms'
   walls on the way's plane: the generator stands them `WAY_WALL` apart there (each 20 back into its room, the doorway
   walled round between, the moved wall's other ends closed; an imported room's walls are its model's, stood 20 back
   in it), since the game pushes Link off a wall within his radius from either side and two walls back
   to back put him through; two rooms' walls with no way between them, facing away from each other, stand
   `LINK_PUSH` (37) apart or more (`tools/check_scenes.py` fails them, with where). Every room must be reached from a
   spawn's. A room's camera is `Room(camera="CAM_SET_...")` (its kind's by default); water is `Water(height, (x, z),
   (x, z), room)`, its surface drawn by the model; a person's walk is `ScenePath([(x, y, z), ...])` in the scene's
   `paths` (path n is `MODPATH_SCENE(n)` in its hours: [A person with hours](#a-person-with-hours)). A dungeon's rooms
   are `ROOM_TYPE_DUNGEON` (the clock is the game's: the one first in each room's list goes at once), its sub-keep
   `GAMEPLAY_DANGEON_KEEP`; its flags are the scene's own (switch, chest, clear), and its line's cycle flags keep
   through the Song of Time the ones that must (`PERSISTENT_CYCLE_FLAGS_SET`, as the game's temples). The game counts
   small keys and the boss key by its dungeon index, `gSaveContext.mapIndex`, which it sets only in its own temples,
   lairs and three overworld scenes: in a scene of the mod's they count on the one it last set (Woodfall Temple's on a
   new file), so a mod whose scene has locks by a key points `mapIndex` at an index of its own as the scene is entered,
   as the Zelda maker's runtime does (`scenekit.KEY_LOCKS`).
   `tools/trial/mod_trial_dungeon.py` is a whole one to read: a loading hall, a door, a shutter, a puzzle, a fight
   and a pool.
4. Outdoors, its region and its animated materials (`tools/trial/mod_trial_field.py` is a whole one):
   - `Scene(outdoor=True, sky=0)`: the game's sky over it (its one sky; `sky` is the sky config, 0 to 10: 0 is clear
     the first two days and clouded the third), drawn in every room, and its light the game's through the day, a
     `DayLight(dawn=Light(...), day=..., dusk=..., night=...)` (each left out is the mod's own: a pale dawn, a clear
     day, an orange dusk, a blue night), the sun moving with the clock. Its model is then drawn lit by that light, its
     parts' colours the faces' own (no light baked in). Leave no ceiling over where the sky should show, and wall it
     round: a wall 240 tall keeps Link in. Its sub-keep is `GAMEPLAY_FIELD_KEEP`. Rain or fog is an actor
     (`ACTOR_EN_WEATHER_TAG` as a `Place`), not the scene's.
   - `Scene(region="REGION_CLOCK_TOWN")`: Link's face on that region of the pause screen's world map while he's in
     it, and the region marked visited (its clouds cleared) as he comes in, as any scene of the region does. None
     (the template's): no face, which is what the game does for a scene of its own in no region.
   - `Scene(spec=3)`: its audio spec, the first number of its sound settings, which picks the reverb its music has
     (0 to 6, `scenekit.AUDIO_SPEC_MAX`; specs 0 to 9 share one audio heap, so none costs memory). Left out, it's the
     game's usual one for its kind: `AUDIO_SPEC_OUTDOORS` (1) outdoors, `AUDIO_SPEC_DUNGEON` (3) with a room of
     `ROOM_TYPE_DUNGEON`, `AUDIO_SPEC_INDOORS` (5) otherwise. The game sets it only when the way in stopped the music (or
     the Final Hours play: `Scene_CommandSoundSettings`), so a way in that keeps the music playing keeps the last
     scene's spec too.
   - A model part's colour may be an animated material: `Scroll("water", (80, 140, 210, 170), speed=(2, 3),
     size=160)` (a texture that flows: `"water"`, `"lava"` or `"mist"`, tinted by the colour, see-through when its
     alpha is below 255; `speed` in quarter texels a frame; one texture across every `size` units, laid flat on each
     face from the side it faces) or `Pulse([(255, 90, 20), (255, 200, 60)], frames=60)` (a colour going round). Six
     at most in a scene (the same one in two parts is one). Its line's draw config must then be
     `SCENE_DRAW_CFG_MAT_ANIM`: `tools/kit.py scene-files` sets it. A material is only a look: a hot floor is a
     surface preset (`"hot"`), deep water a `Water`.
   - A still texture is `Tiled("rock", (150, 120, 100), size=200)` (one of `scenekit.TILED_TEXTURES`: `"rock"`,
     `"strata"`, `"roots"`, `"sinew"`, `"bone"`, `"mire"`, `"masonry"`, `"glyphs"`, `"tiles"`, `"planks"`, `"grass"`,
     `"bricks"`, `"cobbles"`, `"hexes"`, `"mosaic"`, `"knots"`, `"plates"`, `"scales"`, `"crystal"`, `"bark"`, `"ivy"`,
     `"weave"`, `"sand"`, `"snow"`, tinted by the colour, which is what the part comes out on average; one texture across every `size` units). It takes none of the six, and every
     room shares the scene's copy. A new kind is a case of `texkit.tiled_pixels`, its look checked in a render
     (`tools/preview_model.py` decodes it) before it's used.
   - Built things in a room (a ruin's columns, walls, arches, stairs, a spire, huts) are `modelkit`'s ruin pieces
     (`broken_column`, `ruin_block`, `ruin_wall`, `ruin_arch`, `ruin_stairs`, `twisted_spire`, `dome_hut`), each built
     round the origin and put down with `placed`; each is closed but for its foot (and a back set into a wall, left
     out), so its lower faces can be its collision. Two solid pieces that touch stand apart or overlap deeply: faces
     back to back closer than `scenekit.LINK_PUSH` are refused (leave out a face hidden in the other).
   - An actor of the game's that plays a cutscene of its own when it wakes (a Dinolfos', a Wizzrobe's, a Garo
     Master's entrance) needs an entry in the scene's cutscene list, as in the game's dungeons: `Place(...,
     cs=Cutscene())` (its priority, its HUD, how the camera comes back, its letterbox), or a tuple of them for one
     that asks for its next (a Wizzrobe's second phase). The generator chains them after Player's own and writes each
     one's index into its actor entry. Without one an actor's is `CS_ID_NONE`, and one that waits on its own cutscene
     holds Link for good: a mini-boss of the game's placed in a scene of the mod's is tried in a real build first.
     An actor that never ends its own cutscene has one with a `length` (frames: the game ends it), and `chime=True`
     for a puzzle solved: a torch of a group (`Obj_Syokudai`) sets its group's flag only as its cutscene starts, so a
     group without one never opens anything (each of the ruins' torches: `torch_cs()`).
5. Its way in: `scripts/setup.sh` (the decomp needs its entrance scene), then `tools/kit.py new-place door <SCENE_X>
   --room N --pos x,y,z --rot 0,y,0 --to MOD_<NAME>,0` in a quiet room of the game's (`tools/kit.py room` for one):
   the game's framed door, against a wall, with `MODPLACE_WAY_BACK` (put on by itself, since the scene's exit is the
   way back), under the condition you give it (a flag, the half-days). The line:

   ```c
   { MODPLACE_DOOR, 0, MODPLACE_WAY_BACK, 0x40, 0, 0, 0, 0,
     { 100, 0, 200 }, { 0, 90, 0 }, { 0, 0, 0 }, ENTRANCE(MOD_CHAMBER, 0),
     { SCENE_CLOCKTOWER, 0, 0, 0, 0, 0, 0, { MOD_FLAG_NONE, 0 }, { MOD_FLAG_NONE, 0 }, 0, 0, 0, 0, 0 } },
   ```

6. What happens in it is the kit's: an event (`new-actor --kind event`) or solid pieces in its own actor list (a
   `Place` of `ACTOR_OBJ_MOD_SOLID` with `params="MODSOLID_PARAMS(MOD_SOLID_GATE, 0x10, 0)"`), or place lines naming
   its scene; a fight is the game's (its enemies in the room's list, their objects in its `objects`: `check_scenes.py`
   refuses a placed actor whose object the room doesn't load, a keep's aside, and a room's objects past the object
   space or its slots; and a shutter with `lock="clear"` facing into the room) or a room boss (`new-actor --kind room_boss`), whose seal and clear read
   the scene's ways between rooms as in the game's dungeons. Try it in a real build before it's the game's: "Trying a
   scene in a real build" below.
7. Run `scripts/check.sh`, and play-test it: in through the door and out over the passage's floor (back in front of the
   door, facing away from it, a black fade), its title card, a void-out inside (back at the doorway), a game over and
   its continue (inside again), the Song of Time and soaring from inside, the Song of Double Time inside, a dawn and a
   dusk inside (the clock turns them: "Dawn of...", the music), the pause screen (the world map: Link's face on its
   region, or none), in a time stop, and as each form; outdoors, the sky and the light through a whole day (dawn, noon,
   dusk, night: Double Time) and on each of the three days, a material flowing or pulsing (in a time stop too, as the
   game's own scenes' water does: the game runs them by its frame count, which keeps going); with several rooms, each
   way between them both ways (the room ahead loads, the one behind goes, the camera is each room's), a locked shutter
   from both sides, a void-out in a room past the first (back where Link came in), a dawn in a dungeon's room (the clock
   the game spawned).

Rules: a new room is a scene of the mod's own, the scene generator's, never data written by hand or copied from the ROM:
a line of `src/mod_scenes.def` (append only: its place is its scene id and entrance scene, which the save and the
respawn data keep), its description in `tools/scenes/` on `tools/scenekit.py` and `tools/modelkit.py` (`new-scene`), its
files written by `tools/gen_scenes.py` and listed in the ROM layout through the mod's own includes
(`spec/mod_scenes.inc`, `src/code/mod_scene_entrances.inc.c`, `src/mod_scene_table.h`, `src/mod_scene_regions.h`), never
a line of the patch: its world map region, sky, light through the day and animated materials are its description's
(`Scene(region=..., outdoor=True)`, `DayLight`, `Scroll`, `Pulse`), its line's draw config set to match by `tools/kit.py
scene-files`, which writes its files again. It's reached by a place line: a door with `MODPLACE_WAY_BACK` when its way
out is the way back (0xFFFF), never an exit sent into it (the way back reads the respawn data the door writes, which
isn't saved: a scene reached any other way leads out to a fixed entrance), or by an exit of another of the mod's scenes
whose own way out is the way back (the respawn data holds through them). Such a scene has no grotto (but the scene-exit
kind, `Door_Ana` params 0x300) and no owl statue, in its rooms or put in by a place line: a grotto writes the respawn
data, an owl save keeps none (refused by the generator and `tools/check_scenes.py`). Rooms meet only at the ways between
them (`scenekit.Door`), which the scene's transition list has, the generator walling a door's doorway and standing the
two rooms' walls on its plane `scenekit.WAY_WALL` apart: never a door of the game's put in a room's actor list by hand.
Walls back to back anywhere else stand `scenekit.LINK_PUSH` apart or more, or the game pushes Link through them. Every
room is reached from a spawn and has a camera of its own. A room's puzzle and fight are the kit's (solid pieces, events,
a shutter barred until the room's cleared, `ModRoom` or a room boss's `ModBossRoom`). The clock is first in every room's
actor list, a dungeon's too (the generator puts it there), so no list is empty: a room's list zeroes the game's
half-day, and only the game's pass over a list with an entry gives it back, so in a room with an empty one a loading
hall kills itself and a wooden door reads shut. No minimap, dungeon map, compass or small keys: a lock is a switch flag.
No cutscene layers (the game's alternate headers): a cutscene is the kit's director's, and a room that changes with the
story asks a flag through an actor in its list. No owl statue in it, and once shipped it stays in the list.

Caught by: `tools/check_scenes.py` (its line, names and ids, its title, its description and files, nothing without a
line, its exits leading to a spawn that's there, the place lines leading in, the clock in each room's list, no walls
back to back closer than Link's push: `tools/test_scenes.py` tries that check; its files'
objects with their headers first, naming the spec's segments and linked on their own, each room's actor list with an
entry, the clock first; the game's tables with the template's scene at its ids),
the generated-files check (its files, the entrances and the spec from `tools/gen_scenes.py`, which refuses a spawn on
an exit, an exit or camera the scene hasn't got, collision past the game's room for it, a way between rooms whose rooms
or floors aren't right, a room no spawn's reaches, a region, sky or material the game hasn't got, a line whose draw
config isn't its materials'), the linked header (its camera list, its spawns' rooms, its ways between rooms joining its
rooms, every room reached, its sky, its light's settings, its materials' list), the ROM layout, the templates' check
(the template's scenes compiled and linked, an outdoor one in a region with the region rows), the size budget (a
scene's files together).

## An ocarina song

A song Link learns and plays that the game doesn't have: a warp, a note for an event or a boss that listens, or
something a module does. It's a line of `src/mod_songs.def`, heard in free play beside the game's songs
([how-it-works.md](how-it-works.md), "Ocarina songs of the mod's own").

1. `tools/kit.py new-song <NAME> --notes <v><v --does note|warp|module --fight allowed [--to SCENE,spawn]
   [--module m] [--can F,...] [--title "..."] [--teacher Prefix_Name]`: its line at the end of `src/mod_songs.def`
   (`MOD_SONG_<NAME>`, the next id from 0x40, what `lastPlayedSong` holds when it's played), its learned flag (a
   `keep` place flag, `MOD_PLACE_FLAG_SONG_<NAME>`; `--known` for one Link knows from the start), its teaching text
   (`MOD_SONG_TEXT_<NAME>` in `src/mod_song.h`: its title, and its notes in the buttons' glyphs), a module song's
   `onSong` in its module, and with `--teacher` a person who teaches it (`tools/templates/song_teacher.c.in`: its
   talk the kit's, one TEACH line). Its notes are 5 to 8 of `A` `v` `>` `<` `^` (A, C-Down, C-Right, C-Left, C-Up; or their names, comma-separated:
   `"C-Left,C-Down,C-Right,..."`), your own (the ones here are only an example), and never a song of the game's (the
   Termina Field wall's Ocarina of Time songs too, but one of those as itself: titled as it, "Prelude of Light", on the
   ocarina), one inside it or it inside one, nor another line's: the command checks them before it writes anything. A
   warp never leads into a scene of the mod's whose way out is the way back (only a door marking it may); into a scene
   of another game's it has its play-test step without that game's ROM too (`Step(..., without=("oot",))`). Each line
   costs about 32 bytes of the code segment: read check.sh's "code segment" line (the measured budget), and measure
   again only if its warning shows.
   A song Link knows from his own story takes `--untaught`: no teaching text and no teacher (`--teacher` and `--known`
   are refused with it); the actor whose story gives it calls `ModSong_Recall(play, MOD_SONG_<NAME>)` once that story
   has played out, and nothing tells its notes: no message of the mod's, README line or pause screen
   (`tools/check_songs.py` refuses a text that spells them), so the player works them out by ear (the story may hum
   it: `ModSong_Hum`). The README names the song, never its notes.
   A song played on something else than Link's ocarina (a horn, an organ an actor of yours plays) takes
   `--instrument <name>` (one of the game's, `deku_trumpet`...: an `OCARINA_INSTRUMENT_*`), usually with `--known`: it's
   heard only in that instrument's free play, which its actor opens with `ModSong_OpenFreePlay(play,
   OCARINA_INSTRUMENT_X, &this->actor)` (holding still while `ModSong_FreePlayOpen`, a honk a note with
   `ModSong_FreePlayNotes`), and taken with `ModNote_Song` like any other; its notes are checked against that
   instrument's lines and the game's songs. The truck's horn is one (`MOD_SONG_FIRST_HORN`, `ovl_En_Truck`).
2. What it does: a `note` song is taken by whoever listens, `ModNote_Song(MOD_SONG_<NAME>)` from an event's update (or
   a trigger's `MOD_TRIGGER_SONG`, a boss's `MODBOSS_ENC_SONG` line); a `warp` takes Link to its entrance with the
   game's warp fade and the blue warp's sound, where the Song of Soaring would work (refused at the note elsewhere, and
   into a scene of another game's whose pieces aren't in the ROM); a `module` song runs its module's `onSong(play)`
   once, Link free and time moving. A warp into a scene of another game's has its absent step in the play test
   (`Step(..., without=("oot",))`: refused at the note, the game's error), beside the step that needs the piece; the
   developer kit's All songs (`MOD_DEV_ALL_SONGS`) plays a song before its story, on a hollow ROM too.
3. Teach it: its teacher, placed with `tools/kit.py new-place add SCENE_X --room N --actor ACTOR_<TEACHER> --pos x,y,z
   --rot 0,y,0` once check.sh has copied it into the decomp (its model from a generator: a stand-in flame until then);
   or from a person of your own, a TEACH line of its conversation (`ModTalk`: `{ MODTALK_TEACH, { next },
   MOD_SONG_TEXT_<NAME>, MOD_SONG_<NAME> }`), which shows the text and calls `ModSong_Teach` as its box opens: the
   melody plays on the ocarina while the text is up and the flag is set. (An actor that isn't a person calls
   `ModSong_Teach(play, MOD_SONG_<NAME>)` itself as its text begins.)
4. Read its line: its fight rule (`allowed` unless it would break a fight: songs work in boss fights, the user's
   decision) and its ability flags (a warp is `MOD_CAN_TRAVEL`). A boss that must refuse it in its own fight sets
   `ModBossRules_Set(&fight.rules, MOD_ABILITY_SONG, MOD_SONG_<NAME>, MOD_FIGHT_REFUSED)`.
5. Run `scripts/check.sh`, look at its teaching text in the game, and play it (a CI build with **Trial build** ticked
   plays the trial's own song: below).

Rules: a song Link learns and plays that the game doesn't have is a line of the songs' registry, `src/mod_songs.def`
(`src/mod_song.h`, `src/code/z_mod_song.c`; `new-song`), append only (its place is its id, from `MOD_SONG_FIRST`, what
`lastPlayedSong` holds when it's played), never a change to the game's song table or a hook of its own: the message
system asks the dispatcher's `onOcarina` point as Link plays. It's heard only in free play, and a song of the game's on
the same note is the game's; its notes are never a game song's or another line's of its instrument, inside or out
(`tools/check_songs.py`); a line on another of the game's instruments (a horn: `--instrument`, an
`OCARINA_INSTRUMENT_*`, not an instrument of the mod's own soundfont) is heard only in that instrument's free play,
which its actor opens with `ModSong_OpenFreePlay`, never a staff opened and its notes read by hand; its learned state is
its `keep` place flag (`ModSong_Teach` sets it as its teacher's talk begins: a person's `MODTALK_TEACH` line;
`ModSong_Learned` asks it), never a bit of its own; a listener takes it with the kit's note, never by reading
`lastPlayedSong` every frame; it's a line of the ability registry too (`MOD_ABILITY_SONG`), its fight rule asked as it's
heard (`ModBoss_Allows`); and what it does (a warp, its module's `onSong`) waits for Link to be free of the ocarina and
for time to move (a time stop wins).

A song of the game's taken in one place (the Song of Time refused in a scene, the Song of Soaring there a warp of the
mod's, a song handed to a module) is a line of `src/mod_game_songs.def`: `tools/kit.py new-game-song <NAME> --song
time --scene SCENE_X|any --does note|warp|module|refuse --fight allowed [--to SCENE,spawn] [--module m] [--when
ModX_Query] [--say "..." [--tatl] [--text-from 0xNNNN --text-to 0xNNNN]]`: `--tatl` shows the refusal in Tatl's box,
`--text-from`/`--text-to` put its text in a part's band (new-text's `--from`/`--to`: `--to` is a warp's here), and
`--when`'s query is found in the `src/mod_<module>.h` that declares it, its include added to `z_mod_song.c`. The
songs' row of the dispatcher's `onGameSong` point takes it as the game is about to act on it (never while the scene's restriction refuses that song, nor a warp where Soaring is refused or into a scene whose
pieces aren't in the ROM), and a listener
hears it with `ModNote_Hear(OCARINA_SONG_*)`. Its fight rule is its ability line's (`MOD_ABILITY_GAME_SONG`).

Caught by: `tools/check_songs.py` (its notes against the game's songs and the others, its flag a `keep` place flag,
its warp's entrance and module's function real, its warp never into a scene whose way out is the way back; a game
song's line its scene, song, does, warp, module, when and text real, no hidden line under another; an untaught line
never taught nor its notes told; `tools/test_songs.py` tries each refusal), `tools/check_sizes.py` (each song about 32 bytes of the code segment's measured budget), `tools/check_abilities.py` (its line, its fight rule asked),
`tools/mod_flags.py --check` (its flag a row), the templates' check (a line of each kind and the teacher, compiled),
the trial's song in check.sh's trial copy, and the trial route's step in CI.

## Trying a scene in a real build

The trial build (the CI build's `trial_scene`, `tools/kit.py trial`, `MOD_TRIAL=1 scripts/build.sh`, `scripts/trial.sh`)
writes a trial scene, its event and its door into a checkout that's built and thrown away: never run it in one you
commit from, and nothing of it goes into the mod's lists. check.sh writes it into a copy and checks it, so it can't
rot.

Without a ROM nothing here can play-test a scene: check.sh never links the ROM (it checks the trial's files in a copy).
With your ROM set up, `scripts/trial.sh` builds the trial in a scratch copy of the checkout and plays its route there,
bringing back only the report (`out/trial/`; [github-build.md](github-build.md), "A trial build"). Or run the CI build
with **Trial build** ticked
(`trial_scene`; [github-build.md](github-build.md), "A trial build"): it writes the trial into its own throwaway
checkout with the kit's own commands, as you'd run them (`tools/kit.py trial`: `new-actor --kind event`, `new-scene`,
`new-scene --rooms 4 --dungeon` and `scene-files` with `tools/trial/mod_trial_dungeon.py`, `new-scene --outdoor
--region CLOCK_TOWN` and `scene-files` with `tools/trial/mod_trial_field.py`, `new-place door`), builds it
and publishes a patch named apart from the game's, **mm-mod-TRIAL-patch**, with a summary saying where the
trial's door is (worked out from your ROM: a few steps in front of the Clock Tower's door in South Clock Town, facing
where a new file starts). check.sh writes the same trial into a copy of the mod and checks it like the mod's own (its
lists, its files in GCC and IDO, its scenes at their ids in the game's tables and linked on their own), so it can't rot.
Locally, with your ROM, `MOD_TRIAL=1 scripts/build.sh` then `scripts/playtest.sh --route trial` do it, in a scratch
clone of the repository you throw away afterwards: it writes into the checkout's own lists. A change to the generator or the templates is play-tested this way before a scene of the
game's own is built on it.

The trial route plays a scene's life on its own (`tools/playtest/route.py`, every trial build): the way back out of the
trial's door (Link in front of it facing away, its fade black, a temporary switch flag of South Clock Town's kept by the
door's respawn data, and South Clock Town's way in and game over's point made that spot), the dungeon's east passage
out to a spot of its place line's own (`MODPLACE_ARRIVE`: Link there, facing its way, and a game over there brings him
back to it), a void-out (Link put under Player's own -4000: the way in again), a game over (Link's health 0 and
nothing pressed: MM has no menu, the way in again), the pause screen's map in each trial scene, a dawn inside (it comes
in play, never the day's title screen, the clock's actor still there), each with the door's respawn data kept; the
Trial Hall and the Trial Field walked into through the dungeon's wooden door and its side chamber's passages, the
Hall's way back, and the Song of Time played from inside the dungeon. Its rooms too: each room's camera its
description's, the fight room's shutter barred from inside while anything of the room's fights (its Keese killed too),
then the room cleared the game's way (clearedRoomTemp as the last enemy goes, made the scene's by the shutter: no enemy
on a later visit), the wooden door both ways, the side chamber's pool waded into, and a shutter's switch lock (the
niche east of the puzzle room, barred until the floor switch's flag). Each exit floor, door and water box the route
walks to is read from the scene's description, never typed.

## A timer on the HUD

No command: the HUD's timer is the game's own (its clock and digits under the hearts), lent to one owner at a time by
`ModTimer` (`src/mod_timer.h`).

1. `ModTimer_Start(owner, seconds, countUp)` from the owner's update (`owner`: its actor; its C file includes
   `kit/mod_timer.inc.c`, the timer kit, an overlay kit: the code segment keeps only the timer's state and its row),
   at most 5:59.99 (`MODTIMER_SECONDS_MAX`, 359 seconds: the HUD's digits show no more; a count-up given 0 ends there):
   false while someone else has it (another owner, or one of the game's own minigames): try again later.
2. `ModTimer_Left`, `_Elapsed` (hundredths, as the HUD shows them) and `_Done` (ran out) from its update;
   `ModTimer_Add(owner, seconds)` to give time or (less than 0) take it off as it counts (a blow on what's timed); then
   `ModTimer_Stop(owner)`, and in Destroy too.
3. An owner that counts whether or not the timer is free (something timed that a minigame's timer mustn't stop) takes
   the count kit instead: its C file includes `kit/mod_timer.inc.c`, keeps a `ModTimerCount`, and calls
   `ModTimer_StartOrCount(&count, owner, seconds, countUp, x, y)` (the HUD's timer if it's free, else the kit's own
   count), `ModTimer_UpdateCount` from its update, `ModTimer_CountLeft`, `_CountDone`, `_CountAdd`, and
   `ModTimer_DrawCount` from its Draw (its own count as a number at `x`, `y`: `ModHud_Number`), `ModTimer_StopCount`
   in Destroy. The kit holds its own count still in a time stop as it holds the HUD's.

Rules: never `Interface_StartTimer` or the game's timer states by hand (the kit-call lint): the game's timers run on
in a time stop, and the kit holds the owned one still while time is stopped. It ends at a scene change and a game
over by itself. A minigame's timer is its `ModGame`'s (below), not one of its own; a count kept beside the timer for
when it's someone else's is the count kit's (3), never the owner's own frames.

Caught by: the kit-call lint (`Interface_StartTimer`, or a write to `gSaveContext`'s timer arrays, `timerStates` and the
rest, outside `z_mod_timer.c`).

## A minigame

`tools/kit.py new-actor En_<Name> --kind minigame [--quest NAME] [--about "..."]`: a person who starts a minigame
when Link talks to him, on the kit's `ModGame` (`src/mod_game.h`; its code the overlay kit `src/kit/mod_game.inc.c`,
which his overlay includes): from `tools/templates/minigame.c.in`, a run to a mark ahead of him against a 30-second
timer, the time left his score on the HUD, a reward by score, the best kept, his quest begun and finished. He talks
on the kit's conversations (`ModTalk`, as a person: [A person](#a-person)): his offer a question, yes or no (a
two-choice box), whose yes is an EVENT line that begins his game, and his say, won or lost, a line he begins himself
when it's over (`ModTalk_StartAt`, its box opened wherever Link is). It writes
his line at the end of `src/mod_games.def` (his best score's slot in the save: four in all, the last kept for the trial
build's, so three for the mod), his three texts, and
everything `new-actor` writes for an actor.

Left to do:

1. What his game is: its settings in Init (`game.seconds`, `MODGAME_COUNT_UP`; `refuse`, the ability registry's flags
   it refuses, and `rules` with `ModBossRules_Set` for lines of its own; `MODGAME_NO_SONGS`; `MODGAME_AREA` and `area`, a
   `ModTrigger` Link must stay in; its `ModGameReward`s, best first; `MODGAME_SHOW_SCORE`), its score
   (`ModGame_Score`, or `game.score` as it goes), and its goal (`ModGame_End(..., MODGAME_GOAL)`).
2. His texts (`MOD_<NAME>_TEXT_OFFER`, a two-choice box whose choices are its last lines, `_WON`, `_LOST`, written in
   `assets/text/mod_message_data.h`; more lines of his conversation are new-text's) and his model.
3. Which score is the best: his line in `src/mod_games.def` says `MODGAME_BEST_HIGH` (the most); `_LOW` for a time (the
   least, never 0), `_NONE` for none kept.
4. Place him (a `Place` in a scene of the mod's own, or `kit.py new-place add` in a room of the game's), facing the
   way his mark is; set his size budget once he's built.

Rules: a minigame is an actor on `ModGame` (`src/mod_game.h`, the overlay kit `src/kit/mod_game.inc.c`) and a line of
`src/mod_games.def` (append only: its best score's slot in the save); what it refuses is its `refuse` flags and `rules`
(a fight's rules' type, asked by every use of an ability), never a flag of its own. One minigame at a time, never during
a boss fight (`ModGame_Begin` says so, and a fight that begins ends it); `ModGame_End` in Destroy (it's a no-op unless
his game is on), and his traits row `NOT_PERSON` (new-actor's default for the kind: a person the revolver or the truck's
fire kills is only frozen, never destroyed, so his game would never end); the score asked for from Draw
(`ModGame_Draw`), never Update; his talk the kit's (`ModTalk_Update` from his update, `ModTalk_End` in Destroy), its
event line beginning his game, never a box of his own. A time stop wins: everything runs from his update, and
his timer stands still in a time stop.

Caught by: the template compiled by check.sh; `tools/check_quests.py` (no more lines than the save keeps).

## A quest, and the journal

`tools/kit.py new-quest NAME --steps "..." ["..." ...] [--title "..."] [--cycle] [--about "..."]`: a quest of the quest
log, `MOD_QUEST_<NAME>` (`src/mod_quest.h`): its line at the end of `src/mod_quests.def` (its nibble of the save:
sixteen in all, the last kept for the trial build's, so fifteen for the mod; none of `mod_quest.h`'s own names, `NONE`,
`MAX`, `COUNT`, `TEXT_...`) and a message for each step, in a row of free ids, its title in red over each, their defines
`MOD_QUEST_TEXT_<NAME>_<n>` in `src/mod_quest.h`. Kept through the Song of Time, or with `--cycle` begun again each
cycle. `--step-names A,B,...`: each step's name, in order, `MOD_QUEST_<NAME>_STEP_<A>` 1, `_<B>` 2... in
`src/mod_quest.h`, what the code and the tables say instead of a step's number (`MOD_QUEST_FLAG(MOD_QUEST_<NAME>,
MOD_QUEST_<NAME>_STEP_<A>)`); `--from`/`--to`: its texts from a band, as [new-text](#text)'s.

Left to do:

1. Move it on from whatever advances it: `ModQuest_Advance(play, MOD_QUEST_<NAME>, n)` (1 when it's begun), and
   `MODQUEST_DONE` when it's done (the notebook's jingle and "QUEST LOG UPDATED" on the HUD; only forward, so asking
   every frame is fine). A minigame of the template's does both with `--quest NAME`. `ModQuest_Step`, `_Done` read it.
   A table asks and moves it with a `ModFlag` of kind `MOD_FLAG_QUEST`, its id `MOD_QUEST_FLAG(MOD_QUEST_<NAME>, n)`
   (the quest at step n or further on; `MODQUEST_DONE` for done): a place line's condition (`need`, `unless`: a DROP's
   `--need-quest`), a talk's IF (a `ModCond`'s flag) or FLAG (set: `ModQuest_Advance` to n), as the sword master's
   talk begins his quest and moves it on.
2. Look at its steps in the game: they're broken at the plain box's width by the font's own widths
   (`tools/textkit.py`).
3. The journal is the mod's own, `ITEM_MOD_JOURNAL` (its line in `src/mod_items.def`, its `use`
   `ModQuest_UseJournal`: `ModQuest_ShowJournal`, each quest under way a box, A the next, B closes, Link still under
   it), given by whoever begins the first quest Link meets (the sword master's talk, a GIVE line before his quest's
   first step); a quest begun elsewhere gives it too if Link hasn't it (`ModItem_Owned(ITEM_MOD_JOURNAL)`).

Rules: a quest is a line of `src/mod_quests.def` (`new-quest`), append only (a line's place is its nibble of the save
and its slot in every file), 1 to 14 steps, each step's message real and its messages in a row, no name of
`mod_quest.h`'s own; it's moved on with `ModQuest_Advance` and read in the journal (`ModQuest_ShowJournal`, from a pouch
item's press), never one of the Bombers' Notebook's events or a flag of its own for a quest's progress; a table asks
or moves it on as a `ModFlag` of kind `MOD_FLAG_QUEST` (`MOD_QUEST_FLAG(quest, step)`), never a place flag of its own.
One exception: a set of things seen in any order toward a step (the sword master's great blades seen flat) is place
flags the person reads (`keep` rows for a kept quest), the step itself still a `MOD_FLAG_QUEST`, set once the set is
whole.
The quests and the minigames fit the save, less the last of each (the trial build's).

Caught by: `tools/check_quests.py` (the save's room, 1 to 14 steps, each step's message real with a define, every
`MOD_QUEST_FLAG` a quest of the list and a step it has); `tools/check_places.py` (a condition's quest step named by
`MOD_QUEST_FLAG`); `tools/check_mod.py` (the text).

## A developer tool

The developer kit (`src/mod_dev.h`, `src/code/z_mod_dev.c`) holds tools for building and trying the mod's new things
and mechanics: one hit kills, boss blows (a sword blow of Link's on the fight's boss every 30 game frames, through
`ModBossHurt_Read`, while Link's free to strike: a boss's defeat in the play test, `FIRST_DEFEAT`,
`SECOND_DEFEAT`), springs (Link's moves with no item) and the squash target (whatever Link locks on to squashed flat,
in stopped time too: a person's line tried). A new one is a line of its registry, `src/mod_dev.def`:
`tools/kit.py new-devtool <NAME> [--title "..."] [--on] [--about "..."]` writes `MOD_DEV_<NAME>` at the end (its place
is its bit in what the flash keeps for every file: append only), its name on the title screen's Options page (`--title`:
the file select font's letters, digits, space, `-`, `.`, `:`, at most 13), whether it's on in a flash that has never
kept the tools (`--on`), and its two boxes in the Developer Kit's menu (`new-text --choices`: while it's off and while
it's on, `MOD_DEV_TEXT_<NAME>_OFF` and `_ON` in `src/mod_dev.h`). Both places that turn tools on and off pick it up
from its line: the title screen's row (above the Options page's window: the stick up to it from Sound, left or right
to turn it, A for the next tool) and the pouch item's menu (each tool's box, its choices turning it on or off, the next tool, close).

Left to do:

1. Make it do what it does where it acts: `if (ModDev_On(MOD_DEV_<NAME>))`, asked every time it acts (it can be turned
   on and off whenever). Where the game's own code must ask, that's a dispatcher row's point (one hit kills is the
   `dev` row's `onHit`, `ModHooks_Hit` in the collision check), never a new hook of its own; whose blow it is is
   `ModDev_ByLink`'s, and a blow of Link's damage goes through `ModDev_LinksBlow` (the kit's `ModHealth_TakeHit`,
   a boss's `ModBossHealth_TakeHit` and `_HurtByLink`, and a boss counting its own health ask them). Something of Link's that his parents don't lead to
   (a bomb the mod spawns for him) is marked as his with `ModDev_MarkLinks` as it's spawned.
2. A step in the play test that turns it on (`mm.Game.set_dev_tool("MOD_DEV_<NAME>")`, the game's own word
   `gModDev.on`, its LAYOUT row in `tools/playtest/mm.py`), sees what it does by the game's state, and turns it off
   (`step_trial_dev_kit` is one hit kills', on the trial's second enemy), with the Sim taught it.
3. Run `scripts/check.sh` (`kit.py list devtools` checks every name against the font), and add it to the README and
   [how-it-works.md](how-it-works.md), "The developer kit".

Rules: a developer tool is a line of the registry, asked with `ModDev_On`, never a debug flag, `#define` or save bit of
its own; what it changes is nothing at all while it's off. Its state is the flash's (the options page, for every file),
never a file's save.

Caught by: `kit.py list devtools` (check.sh's lists step: a name the title screen can't draw), the compile-time count in
`z_mod_dev.c` (at most 32), `tools/check_mod.py` for its boxes (a choice box's choices last), the hook check for the
patch's lines, and the play test.

## A step in the play test

Every CI build plays its ROM ([github-build.md](github-build.md), "The play test"; [how-it-works.md](how-it-works.md),
"The play test"): the normal build along the **normal** route, a trial build along the **trial** route. A new thing
goes into the trial build and gets a step in the trial's route (`ROUTES["trial"]`, `tools/playtest/route.py`), so it's
play-tested there before anyone plays it by hand:

1. Put it in the trial build: in `tools/trial/` (a scene's description) or in `tools/kit.py trial` (the kit's own
   commands, as a user runs them; its code in kit.py's part `tools/kit_parts/trial.py`), so the trial checkout has it. check.sh writes the trial into a copy and checks it.
2. Add a step to the trial's route, `ROUTES["trial"]` in `tools/playtest/route.py` (its code is in its parts,
   `tools/playtest/route_parts/`: the routes in `routes.py`, a step's function in its feature's part, the runner in
   `runner.py`): a generator that drives the game with the runner's helpers and waits on its state, each wait with a budget of frames. The helpers that wait are
   generators too, each run with `yield from`: `yield from r.walk_to(x, z, tol, frames, what)`, `yield from
   r.press("A")`, `yield from r.press_until(...)`, `yield from r.wait(cond, frames, what)`, `yield from r.steady(read,
   still, frames, what)` for a reading that's ready once it stops changing (a light's blend, the solid pieces
   attached), `yield from r.warp(entrance, scene, label)`, `yield from r.settle(...)`, `yield from r.arrive(label)` to
   measure a place, `yield from r.idle(frames)` (only where nothing in the game says when, never before a read);
   plain calls are `r.note(key, value)` for a number in the report, `r.pad(...)` and
   `r.event(text)`. One called without `yield from` would do nothing, so the runner fails the step as the harness's
   mistake (and a step whose function never yields). It raises `Fail("place", ...)` saying what it saw when the thing
   didn't happen. It asks the game through `mm.Game`
   (`scene()`, `room()`, `link_pos()`, `find_actors(id)`, `switch_flag(n)`, `flag("MOD_...")` by the save-flag
   registry's name, `text_box()` (a text box up: the scene's title card, `title_card()`, isn't one), `door_offered(door)`,
   `giant()` (the Giant's Mask: Link's mask, size and change, the meter, the C buttons' statuses), `set_magic(n)`...). A walk for something the game decides ends on the game's
   own condition, `r.walk_to(..., until=...)` (a door is opened once `door_offered` says the game offers it, never at
   a distance of the route's own), and a room is asked where the game has finished changing it (past a loading hall's
   far loading plane, not at its middle). A step that isn't the route's start isn't `critical`: when it fails the route
   goes on (into the next place by a warp if it must). A message of the game's that a step reads through (a get-item
   text, the item prompt) has its shape in `tools/kit.py game-text ID|GI_NAME` (its boxes and lines, from your
   extracted ROM, numbers only); the simulation's `BREAKS` must agree with it, which `test_playtest.py` checks when
   the ROM's text is extracted. A boss's later phase or its defeat is reached with the developer kit's boss blows
   (`set_dev_tool("MOD_DEV_BOSS_BLOWS")`, with `MOD_DEV_ONE_HIT_KILL` a phase a blow; off again after), never by
   aiming Link's sword or writing its health past its last line: `FIRST_DEFEAT`. The bow is fired with `yield from
   r.fire_bow(button, what)` (its C button held until the game's arrow is nocked, `Game.nocked_arrow()`, and the
   string drawn, then let go: the arrow's type returned) and lowered after with `yield from r.lower_bow(what)` (B until
   `Game.aiming()` is false), never a C button held by hand in a part that puts a bow on one (`test_bow_fired`).
3. A new offset or number it reads goes into `LAYOUT` (`tools/playtest/mm.py`) with its C expression: check.sh
   compiles it with IDO against the headers and fails on a difference. Never a number by hand outside it.
4. Teach the simulation in `tools/playtest/test_playtest.py` what the step waits on (from the decomp, or the mod's own
   code), so check.sh runs the step's logic: `Sim` in its part `test_parts/sim.py` (the memory route's `MemorySim` in
   `memory_sim.py`).
5. Run the CI build with **Trial build** ticked: the run's summary and its **Play test** job say pass or fail.
   Locally, with your ROM: `scripts/trial.sh` (the trial built in a scratch copy outside the checkout, its route
   played there, the report brought back into `out/trial/`; `--only STEP --repeat 5` for one step over seeds).
6. If it's a heavy moment (a boss, a big overlay, a crowd, a streamed object), measure it against the margin too
   ([how-it-works.md](how-it-works.md), "Memory"). A trial thing: its trial step calls
   `memory_window(r, label, frames)` once the thing is there (a scenario of the report, sampled for `frames` frames).
   A thing of the normal build: a `memory_scenario(label, entrance_scene, scene, setup, then, wait_for, frames)` line in
   `MEMORY` (`tools/playtest/route.py`, its part `route_parts/routes.py`; `entrance_scene` an `ENTR_SCENE_*` name, `scene` and `wait_for` names of
   `LAYOUT`), its set-up written as the save keeps it (`Runner.warp` runs it as the warp in is under way), so every CI
   build measures it. `MEMORY` runs on both routes, so a trial-only scene or actor never goes there. A moment that
   needs a piece of another game is `memory_scenario(..., needs=("oot",))` (Step's `needs` and `without`): a named
   skip on a ROM without it, never measured hollow, beside its twin `without=("oot",)` (the awakened Master Sword's
   moments, `AWAKENED_MEMORY`). What Link does while it's sampled is its `drive=` (a generator a frame a frame:
   ghosts thrown, a charge let go), and what it's measured with may be several `holds` (a list). A place line
   that brings one of the mod's actors into a scene of the game's gets a row there too, in that scene and waiting for
   that actor (`test_place_moments` reads `sPlaceLines` against each row's `scene` and `wait_for`). A part that adds
   code measures again (a CI run, `tools/mod_memory.py --measured`: [github-build.md](github-build.md), "Memory").

7. A boss's fight is soaked, not only waited for: `samples = yield from soak_fight(r, label, "ACTOR_BOSS_X", boss,
   frames, read, rules, ring)` (`tools/playtest/route.py`, its part `route_parts/first.py`) leaves it running `frames`
   frames with Link's health kept full and Link kept inside the ring (a `g.boss_ring`-shaped dict), boxes closed,
   `read(g, boss)` sampled every frame (its fields' `LAYOUT` rows, as `mm.Game.first` reads the first boss's), and fails
   on the boss gone, the camera's eye under the floor under it or the boss past its ring and the playable area's slack;
   each rule, `rule(r, samples)`, raises `Fail` at what the boss's C says can't happen (the first boss's: his deck never
   dealing a card twice before its bag refills, his state always one of his enum's, his feet on his floor while he
   stands). Numbers his C keeps to itself (an enum, a deck, a health) are read from it (`mm.first_fight`), never typed
   in. Then a time stop laid over it (`g.time_stop`: every traced field still) and each phase's line crossed by writing
   his health where the line is read where he chooses (a line his hit handler crosses needs a blow: not by a write).
   `FIRST_FOUGHT` is the example.

Rules: every step waits on the game's own state (read through `mm.Game` at `LAYOUT`'s offsets, never a number by hand)
with a budget, never on a count of frames or seconds alone, and a walk for something the game decides ends on the game's
condition. What a run publishes (numbers and pass or fail only, frames only with the opt-in `play_test_frames`,
`--frames` locally) is [github-build.md](github-build.md)'s, "The play test". A timing-sensitive step is checked over
several seeds (`--only STEP --repeat N`) before one green run is trusted, never under load; a known emulator issue (a
failure only the emulator has, its high-level RSP say) is a named skip, never a silent one: the step is kept, marked
`Step(name, run, skip="what the issue is, the CI run it was seen in")` (`warp_step` and `trial_warp_step` take `skip=`
too), so it isn't run, doesn't fail the run, and is listed as skipped with its reason in the table and the verdict.
Never a step taken out, commented out or its failure caught. Before a new failure becomes a skip, it's tried again: with
its own seed (the report's `reproduce: scripts/playtest.sh --seed N`) and a few others under the recompiler (CI's:
`--only STEP --repeat 5`), then with `--cpu pure` (the core's interpreter: it passes the whole normal route). A skip is
right only if the step fails under the recompiler on every seed and passes under the interpreter; its text names the
setting and the seeds that showed it, and the CI run where it was seen. No failure is ever retried by itself under
another CPU. An issue of the rendered pass's video plugin alone (a crash or hang only with `--render`, gone when the
same seed is run headless) is `Step(..., skip_render="what, where seen")`: skipped only with `--render`, listed as a
skip is; headless the step runs. A step that needs a piece of another game is `Step(..., needs=("oot",))` (or `"sm64"`):
on a ROM that hasn't that game's pieces filled (a build or a CI run without its ROM) it's a named skip that says which
secret or ROM was missing (listed as not for the ROM played, never as an emulator issue), never a failure; its absent
case is `Step(..., without=("oot",))`, run on the hollow ROM (`scripts/playtest.sh --rom
decomp/build/n64-us/mm-n64-us-compressed.z64`) and skipped on the filled one. What catches what: check.sh (the layout,
the steps against the simulation), the Check workflow (the harness's self-test on its own program), and the CI build
(the route itself).

Look at your thing once, locally: a line in its step, `r.look("what")` where it's showing (and, before it, `yield from
r.face(x, z)` to turn Link and the game's camera toward it), then `scripts/playtest.sh --frames --only STEP` (a trial
step from a copy: `scripts/trial.sh --keep`, then `--route trial --frames` in it) writes its picture into `frames/`
beside the report. `look` does nothing headless and only notes the screen's numbers with `--render`; `face` moves
nothing without `--frames`, so CI's run is the same with them. The picture is a frame behind the game
(docs/how-it-works.md, "The play test"), so look where it has held a frame. The frames are pictures made from your ROM:
keep them to yourself, never commit or publish one; what you saw goes into words. Size, pose and feel are taste: say
what you saw to the user rather than tuning it; a fault (a missing face, a wrong texture) is fixed in its generator or
kit.

A part of the screen in numbers: `r.screen_rect(x, y, w, h, colour=...)` (with `--render`; None headless) reads a
region in the N64's screen (320 by 240, from the top left) and gives the share of it lit, near a colour and changed
since the last read of the same region. Take its places from the kit's defines through `LAYOUT` (a quest's notice
`MODQUEST_NOTICE_X`/`_Y`, a minigame's score `MODGAME_SCORE_X`/`_Y`, a boss's bar `MODBOSS_BAR_*`, the hints'
`MODHUD_HINT_WIDTH`/`_HEIGHT`), never numbers by hand. It's numbers to note first: the minigame's step notes its
quest's notice (idle noise, as the run begins, after) and its score; an assertion comes only once real rendered runs
have set its floor.

What the game plays, in numbers: `got = yield from r.heard(frames, freqs=(...))` listens for that many frames (every
run: the audio plugin, `tools/playtest/audio.c`; None in the simulation) and gives the level over them (`rms`, `peak`
of 16-bit samples) and each frequency's energy over the window and by quarter (a tune's notes rising in turn). The
scene's music is in the mix, so it's numbers to note (the trial's chime notes its four notes), never an assertion
until local runs have set one apart from the music. Each checkpoint has its `sound` level already, and a route silent
from start to end fails by itself.

## Moving something onto the kit

A site in a check's allow-list (`tools/check_kit_calls.py`'s `ALLOWED`: a hand fill, a song started by hand, a
distortion or quake) moves onto the kit only if it looks and sounds the same, frame for frame. That's shown with a
**trace**: the play test keeps a step's numbers each game frame (`--trace STEP`: the active camera's eye, the point it
looks at and its fov and tilt; the screen's fill, `Play_FillScreen`'s registers, on and RGBA; the main music's sequence
and tempo; the distortion's request and the quake's first; Link's cutscene action), keyed by the game's own frames
since the step began and stored run-length in `playtest.json`'s `traces`, and `tools/playtest/compare.py` compares two
runs' traces.

1. On the commit before the move: `scripts/playtest.sh --no-jitter --only STEP --trace STEP --out out/before` (the
   jitter off, so both runs play alike: The play test, how-it-works.md; a seed, `--seed N` in both, will do too).
2. On the commit after it, the same into `out/after`.
3. `python3 tools/playtest/compare.py out/before/playtest.json out/after/playtest.json` (`--tol` for how far numbers
   may be apart, 0.5 by default; `--trace LABEL` for one). It prints, for each trace, the first game frame where a
   value differs with both values and how many frames differ, a trace only one run has, and each step whose frames
   differ; it exits 0 for identical, 1 for different, 2 for runs it can't compare (a different seed, jitter or CPU is
   refused: it isn't a comparison). A fill that draws nothing (off, or on at alpha 0) compares as one off fill,
   whatever colour its registers kept: a fill put off by hand keeps its last colour, the kit's off (`ModBossFlash`)
   has none. The commit message quotes its result line.
4. A site on no route (the companion's shard cutscene, the Salesman's dance) needs a step first, so its trace can be
   taken. A step may also trace a part of itself: `with r.tracing("label"): yield from ...`.

Numbers only: never `--frames` for this.

## The mod-wide kit at a glance

### The dispatcher's points

The game calls the modules only through `src/code/z_mod_hooks.c`, a row per module in `sModules`, run in table order
(`kit.py list modules`): its `MOD_MODULE("name")` line, then `MODHOOK_AT(point, function)` for each point it has, in the
points' order below (and none for the rest). [how-it-works.md](how-it-works.md), "The lifecycle dispatcher", has where each is called from.

| Point | When |
| --- | --- |
| `onSceneStart` | A scene starts, before its actors spawn |
| `onSceneSettled` | The first frame of the scene with no transition on (take what the scene before carried here) |
| `onCycleReset` | The Song of Time, and a moon crash's reload |
| `onFileLoad` | A file is loaded, before it's read (after every `onCycleReset`) |
| `onMoonCrashBefore`, `onMoonCrashAfter` | Around a moon crash's reload of the file |
| `onSaveRead` | A file has just been read in (a normal or owl save, or after a moon crash): migrations |
| `onRoomActors` | The game is about to spawn a room's own actors: as it loads, and at each dawn and dusk Link spends in it (even in stopped time): places |
| `frameInput` | Every frame, before Player reads its input, even in stopped time: claims, toggles, powers |
| `onDied` | Every frame of a game over (so it must be the same done once or many times) |
| `frameWorld` | Every frame after all of the above and the input filter; skipped while a time stop is on |
| `post` | After Player's update: the frame's claims end, a gone boss's fight ends, the continue choice, what Link holds kept as his (the developer kit) |
| `telescope` | Every frame Link looks through a telescope (Player's update doesn't run) |
| `drawHud` | The HUD, after Link's hearts (the boss bars; the HUD's hints, `ModHud_Hint`, asked for during the frame); also while paused (see [A HUD hint](#a-hud-hint)'s rules) |
| `onOcarina` | Every frame Link plays the ocarina, before the game looks for a song of its own (in stopped time too): true takes the notes (the songs' row only) |
| `onHit` | A blow the game's collision check found, about to go into the actor's `colChkInfo.damage`: each row gives what it does (the developer kit's row only: one hit kills) |
| `onOptions` | The title screen's options page in the flash, read in at the file select's start, or about to be written as its Options page closes: each row reads or writes its own bytes past the game's (the developer kit's row only) |
| `optionsMenu`, `optionsDraw` | The file select's Options page (no PlayState): a row of the mod's with the game's two (drawn above the page's window), its input taken and drawn (the developer kit's row only) |
| `onNewFile` | A new file made at the file select: what a file of the mod's starts with (the story's row only) |
| `onFirstCycle` | A first-cycle file opened, its day, time and entrance put in: where it starts (the story's row only) |
| `onEntrySpawned` | One of a room's actor list's entries just spawned, or a place line's added actor: what its actor is to be like, known by its origin (`ModActor_EntryOrigin`: the NPC kills' row, the squash's) |
| `onLinkHurt` | A blow about to change Link's health: what it changes by, each row given the one before's (the companion's guard, then the fire hearts; in stopped time too) |
| `drawMoon` | The moon just drawn, its matrix current: what the mod draws on it (the truck's row only: the scar) |
| `onTalk` | Link takes a person's offer (Player's talk handler): a row claims the person by filling a `ModSay`, the first claim's voice spoken (see [A game person's talk](#a-game-persons-talk)) |
| `onGameSong` | A song of the game's about to be acted on in free play: a row takes it (`MODHOOK_SONG_TAKEN`), refuses it (`_REFUSED`, or a text of its own) or leaves it the game's (`_OWN`; the songs' row only) |
| `drawLink` | Link about to be drawn: what he wears asked (`ModWear_On`), nothing drawn (see [Something on Link's limbs](#something-on-links-limbs)) |
| `drawActor` | Every actor drawn, just before its own draw and just after (`done`), in stopped time too: how it's drawn, never something of the row's own (another shape: `ModActor_ReshapeBegin` and `_End`, the squash's row) |

What Link rolled into (a tree, a Beaver Race ring) and the bodies his own overlaps (the game's collision pass,
`ModHooks_OnBodies`) aren't columns: Link's kit keeps them as his contacts, and an actor asks `ModLink_Bonked(play)`,
`ModLink_Stomped(play, actor)` or `_Bumped` from its update (the frame he did, a solid the frame after, or the first
one time moves again after a time stop). Nor is
Player's driving action: `Player_Init` hands it to Link's kit (`ModHooks_PlayerInit`), which keeps it as Link's seat
(`ModLink_Seat`, `ModLink_Seated`). A vehicle is a line of the vehicle kit's registry (`sVehicles` in `z_mod_link.c`,
`src/mod_vehicle.h`; the overlay kit `src/kit/mod_vehicle.inc.c`): its rules are [An actor](#an-actor)'s.

In a frame, each row's `onSceneSettled`, `frameInput` and `onDied` run together, row by row; then Player's copy of the
pad is filtered once (`ModInput_Filter`); then every row's `frameWorld`.

### How long state lasts

| Lifetime | Where it's kept, and who resets it |
| --- | --- |
| A frame | Input claims (ended by the `input` row's `post` and at a scene start) |
| A scene visit | A module's state reset in its `onSceneStart`; an actor's own fields (Destroy clears what points at it) |
| Into the next scene | The mailbox: `ModScene_Carry(MOD_CARRY_X)` (a number with it: `ModScene_CarryValue`, read with `ModScene_ArrivedValue`), taken with `ModScene_Arrived` and `ModScene_Done` (`src/mod_scene.h`); a cycle reset or a loaded file drops it |
| A day (RAM) | Kept with the cycle's minutes it began at (`ModClock_CycleMinutes()`, `src/mod_timer.h`) and let go a `MODCLOCK_DAY_MINUTES` on: the squash's records (`onCycleReset` forgets them sooner) |
| A cycle | RAM reset in `onCycleReset`; save-flag rows `cycle` and `cycle` place flags; `modSave` fields its module clears |
| A file, in RAM | Reset in `onFileLoad` |
| The save | Save-flag rows `keep` (through the Song of Time) and `keep+crash` (put back after a moon crash's reload), `keep` place flags, and `modSave` |

### Input owners

Every button the mod takes and every A or B label it shows has an owner in `sOwners` (`src/code/z_mod_input.c`)
with a priority: a claim is refused while a higher priority has the button, and the later claim of the same priority
wins. `kit.py list owners` lists them by priority. A claim (`ModInput_Claim`) lasts one frame: one made in a
`frameInput` counts that frame, one made by an actor the next. `ModInput_Take` hides buttons from Player without a
claim (`ModInput_TakeNow` at once, from an item's press in the middle of Player's update); `ModInput_Pressed` reads the raw pad; `ModInput_ShowLabel` shows a label without the button. A held button and
the stick are read by the owner that has them (`ModInput_Held(owner, button)`, `ModInput_Stick(owner, &x, &y)`, or as a push and a way `ModInput_StickDir(owner, &mag, &angle)`:
claimed this frame or the last). What the game does with a button of its own after the
frame's claims have ended (the minimap's L) asks `ModInput_GameMay` (a query the patch may call: no owner claims it; a
take doesn't keep it from the game, so an owner that must claims), and an actor's A prompt `MOD_LINK_A_FREE`
(`ModInput_TakenOver`: no owner whose line says `MODINPUT_TAKES_OVER`, telekinesis, holds A; a new owner's line says
`0` unless it takes Link's controls over); a weak claim of A that gives way to Player's own talking or opening is
`ModInput_ClaimIdle` (`ModInput_ClaimIdleEx` with what it takes: `MODINPUT_IDLE_TAKES_ROLL` for a held jump, whose
press is `ModInput_IdlePressed`). The arbiter's rules (never off `CONTROLLER1`, never Player's input stripped or a label set by
hand) and what's still outside it: [how-it-works.md](how-it-works.md), "The input arbiter".

### Holds on Link

`ModHold_Begin(play, by, kind)` holds Link (`MOD_HOLD_CUTSCENE`, which ends a time stop, or `MOD_HOLD_ANIMATION`, an
attack's pose) and is refused while someone else holds him; `ModHold_End(play, by)` lets go only of `by`'s own hold;
`ModHold_Kind(player)` is what anything that reasons about a held Link asks. `ModBossCam` holds through it. The few
holds still taken by hand are on the kit-call lint's allow-list. The rules: [how-it-works.md](how-it-works.md), "Holds
on Link".

### The registries

| Registry | Where | Asked with | Listed by |
| --- | --- | --- | --- |
| Items (the pouch) | `src/mod_items.def` (`src/mod_item.h`, `z_mod_item.c`) | `ModItem_Give`, `_Owned`, `_Press`, `_IsModItem`, `_Icon`... | `kit.py list items` |
| Abilities | `src/code/z_mod_ability.c` (`src/mod_ability.h`), the pouch's lines from `mod_items.def`, the blades' from `mod_blades.def` | `ModAbility_Active`, `_Flags`; a fight's answer, `ModBoss_Allows`/`_TryUse`/`_Spend` | `kit.py list abilities` |
| Blades (B) | `src/mod_blades.def` (`src/mod_blade.h`, `z_mod_blade.c`), chosen in the pause menu's blade slot, kept in `modSave.blade`, `bladeOwned`, `bladeFlat`; a swing read by the overlay kit `src/kit/mod_blade_swing.inc.c` (`src/mod_blade_swing.h`); what one bats flown by the overlay kit `src/kit/mod_launch.inc.c` (`src/mod_launch.h`) | `ModBlade_Give`, `_Take`, `_Replace`, `_Choose`, `_Owned`, `_Chosen`, `_InHand`, `_FxOf`, `_Stomp`, `_TakeStomped`, `_Lay`, `_Unlay`; `ModBladeSwing_Init`, `_Update`, `_Edge`, `_Reaches`, `_Struck`; `ModLaunch_Sky`, `_Back`, `_Fall`, `_Fly`, `_Let`, `_End`, `_Refuses` | `kit.py list blades` |
| Wears (on Link's limbs) | `src/mod_wears.def` (`src/mod_wear.h`, `z_mod_wear.c`) | `ModWear_On` every frame it's worn (a `drawLink` row or an actor's Draw), `_Start`, `_Keep`, `_DrawHere`, `_Worn` | `kit.py list wears` |
| Actor traits | `sActorTraits`, `src/code/z_mod_actor.c` (`src/mod_actor.h`) | `ModActor_Has`; what a line goes into, `ModActor_LineHits` (the overlay kit `src/kit/mod_line.inc.c`: the hookshot's path) | `kit.py list traits` |
| Save flags | `tools/mod_flags.py`, writing `src/mod_flags.h` | their generated names (a place flag: a `ModFlag` of kind `MOD_FLAG_SAVED`) | `kit.py list flags` |
| The save area | `SaveInfo.modSave`, `src/mod_save.h` | its fields | `kit.py list flags` |
| Input owners | `sOwners`, `src/code/z_mod_input.c` (`src/mod_input.h`) | `ModInput_*` | `kit.py list owners` |
| Modules | `sModules`, `src/code/z_mod_hooks.c` (`src/mod_hooks.h`) | the dispatcher | `kit.py list modules` |
| What Link can do | `MOD_LINK_*`, `src/mod_link.h` | `ModLink_CanAct(play, needs)` | the header |
| Link's movement requests | `gModLinkMove`, `src/code/z_mod_link_move.c` (`src/mod_link.h`) | `ModLink_RequestJump`, `_RequestJumpEx`, `_JumpFor`, `_JumpOnA`, `_ForceRun`, `_SpeedFloor`, `_SpeedScale`, `_AirVelocity`, `_FallLimit`, `_FallScale`, `_FallHeight`, `_StompBounce`, `_StompBounceOff`; `_OnFeet`, `_Airborne` | the header |
| Link's contacts (what he lands on and bumps) | `gModLinkContacts`, `src/code/z_mod_link_move.c` (`src/mod_link.h`); who never counts, `MOD_ACTOR_NO_STOMP` | `ModLink_Stomped`, `_Bumped`, `_Bonked`, `_Contact`, `_ContactCount`, `_ContactAt`, `_Landed`, `_StompBounced` | the header |
| Link's dash | `gModLinkDash`, `src/code/z_mod_link_move.c`; its checks the overlay kit `src/kit/mod_link_dash.inc.c` | `ModLinkDash_Try`, `ModLinkDash_MayStand`; `ModLink_Dashing`, `_DashEnd` | the kit |
| Vehicles (Link's seat) | `sVehicles`, `src/code/z_mod_link.c` (`src/mod_vehicle.h`; the overlay kit `src/kit/mod_vehicle.inc.c`) | `ModVehicle_Enter`, `_Leave`, `_Driving`, `_Line`, `_Eject`, `_TakeEject` | the table |
| Text | `assets/text/mod_message_data.h`, defines in the features' headers | `Message_StartTextbox` | `kit.py list text` |
| Songs | `src/mod_sequence_table.h` (included by the sequence table) and `spec/mod_sequences.inc` | `ModBoss_PlayTheme` | `kit.py list songs` |
| Music owners | `sOwners`, `src/code/z_mod_music.c` (`src/mod_music.h`) | `ModMusic_Want`, `_WantSilence`, `_Play` | `kit.py list music` |
| The clock's holders | `MODCLOCK_BY_*`, `src/mod_timer.h` (a time stop, a boss fight, the gathering) | `ModClock_Hold`, `_Release`, `_Held` | the header |
| Actor slots | the actor table (through the patch) | | `kit.py slots` |
| Size budgets | `BUDGET`, `tools/check_sizes.py` (an overlay's, an object of the mod's own's or a scene's fails past it, the code segment's warns) | | check.sh prints the sizes |
| The memory budget | `tools/mod_memory.py` (`MARGIN`, `MEASURED`, `FLOORS`; the code budget and the system heap's floor from them) | `tools/check_memory.py` (the CI build's map; `--static` without a ROM), the play test's memory route | `tools/mod_memory.py` |
| Places (vanilla rooms changed) | `sPlaceLines`, `src/code/z_mod_place.c` (`src/mod_place.h`) | the `place` row, at each room pass (a DROP's enemy every frame, what it drops a row of `En_Mod_Pickup`'s `sRows`) | `kit.py list places`, `kit.py room` |
| Solid pieces | `src/mod_solids.def` (`src/mod_solid.h`), shapes in `tools/gen_solid_pieces.py` | `ModSolid_Attach`, `_Fits`; placed by ADD lines of `ACTOR_OBJ_MOD_SOLID` | `kit.py list solids` |
| Water that rises and falls | `ovl_Obj_Mod_Water` (`z_obj_mod_water.h`, `OBJ_MOD_WATER_PARAMS`) over a scene's water box (`scenekit.Water`) | its switch flag; `OBJ_MOD_WATER_TURN` from another actor (the Drowned Bell's toll) | the header |
| Ice that melts | `ovl_Obj_Mod_Ice` (`z_obj_mod_ice.h`, `OBJ_MOD_ICE_PARAMS`): a wall, a frozen fall, a block holding what's in it (`MOD_ACTOR_HOLD_ICE`) | a Fire Arrow's blow (`DMG_FIRE_ARROW`: the Ember Censer's gout); sets its switch flag as it's gone | the header |
| Things a shock wakes | `ovl_Obj_Mod_Shock` (`z_obj_mod_shock.h`, `OBJ_MOD_SHOCK_PARAMS`): a coil, an iron post in a row, a gear lift | a shock (`MOD_SHOCK_DMG`, `src/mod_shock.h`: the Soulstring's spirit); sets (a lift puts) its switch flag | the header |
| Scenes of the mod's own | `src/mod_scenes.def`, descriptions in `tools/scenes/`, written by `tools/gen_scenes.py` | `ENTRANCE(MOD_X, spawn)`, a DOOR place line in | `kit.py list scenes` |
| Objects of the mod's own, imported models | `src/mod_objects.def`, descriptions in `tools/models/`, written by `tools/import_model.py` | `OBJECT_MOD_<NAME>` in an actor's profile and a room's objects; `ModObject_Request` | `kit.py list objects` |
| Ocarina songs of the mod's own | `src/mod_songs.def` (`src/mod_song.h`, `z_mod_song.c`), each also a line of the ability registry (`MOD_ABILITY_SONG`); a line on another instrument (a horn) heard only in its free play | `ModNote_Song` to listen, `ModSong_Teach`, `_Learned`, `ModSong_OpenFreePlay`, `_FreePlayOpen`, `_FreePlayNotes` | `kit.py list ocarina` |
| Quests | `src/mod_quests.def` (`src/mod_quest.h`, `z_mod_quest.c`), steps in `modSave.questSteps`; the journal `ITEM_MOD_JOURNAL` | `ModQuest_Advance`, `_Step`, `_Done`, `_ShowJournal`; a table's `ModFlag` of kind `MOD_FLAG_QUEST` (`MOD_QUEST_FLAG(quest, step)`) | `kit.py list quests` |
| A game person's own lines, by name | `src/mod_game_texts.def` (`src/mod_game_text.h`: `MOD_GAME_TEXT_<NAME>`, the first message's id), the words the player's ROM's | `ModTalk_Pick` and a `MODTALK_TEXT_PICKED` line (a remake's) | `kit.py list game-texts` |
| Minigames | `src/mod_games.def` (`src/mod_game.h`, the overlay kit `src/kit/mod_game.inc.c`), best scores in `modSave.gameBest` | `ModGame_Begin`, `_Update`, `_End`, `_Reward`, `_Draw`; the HUD's timer `ModTimer_*` | `kit.py list games` |
| Sound effects of the mod's own | `src/mod_sfx.def` (through `src/mod_sfx_bank.h`), sounds in `tools/sfx/`, written by `tools/gen_sfx.py` | `NA_SE_MOD_*`, played as the game's | `kit.py list sfx` |
| The mod's soundfont | `tools/instruments/`, written by `tools/gen_soundfont.py` | `SF41_<NAME>` in a sound or a song | `kit.py list instruments` |
| Skeletons (an armature's, or a rig's) | descriptions in `tools/models/` (`skeleton=`), written by `tools/import_model.py` through `tools/animkit.py` | `ModSkel_Init`/`_Update`/`_Draw`, `ModAnim_Play`/`_Done` (`src/kit/mod_anim.inc.c`) | `kit.py list skeletons` |
| Developer tools | `src/mod_dev.def` (`src/mod_dev.h`, `z_mod_dev.c`), kept for every file in the flash's options page | `ModDev_On(MOD_DEV_X)`; a blow `ModDev_LinksBlow` | `kit.py list devtools` |

### The boss kit

In `src/mod_boss.h` and `src/code/z_mod_boss.c`, and its parts by domain (`src/mod_boss_<domain>.h`, included by
`mod_boss.h`, and `src/code/z_mod_boss_<domain>.c`): what's in each part is [boss-kit.md](boss-kit.md), "What's in it".
Some of its pieces are overlay kits (`src/kit/*.inc.c`),
compiled into the actor that includes them after `mod_boss.h` (or `mod_event.h`, `mod_enemy.h`) and costing the code
segment nothing.

### The general names, for puzzles and events

`src/mod_event.h` brings in the kit's pieces that any actor uses, for everything that isn't a boss. Their functions
and constants are defined under the general names (`src/mod_boss_spawn.h`, `src/mod_boss_room.h`,
`src/mod_boss_rules.h`); a boss reads them under its own, the macros of `src/mod_boss_names.h` (no code of their own).
The types are the other way round: the structs keep the boss names, and the general ones are `mod_event.h`'s typedefs
of them (IDO lays out a file's `.bss` by how many typedefs come before it, so moving them changed the ROM).

| General name | A boss's name for it | What's an event's own |
| --- | --- | --- |
| `ModTrigger`, `MOD_TRIGGER_*`, `ModTrigger_Circle` ... `_Reset` | `ModBossTrigger` | `ModTrigger_ForCutscene` waits on the side gate (`MODBOSS_GATE_SIDE` in its `gate`); `ModTrigger_ForReadyLink(&trig, frames, allow)` with Link ready for a hold too (a walk-up cutscene's) |
| `ModFlag`, `MOD_FLAG_*`, `ModFlag_Get`/`_Set`/`_Clear` | `ModBossFlag` | `MOD_FLAG_SAVED`: a place flag, `MOD_PLACE_FLAG_*`; `MOD_FLAG_BYTE`: a registry byte not 0 (read only) |
| `ModCond`, `MODCOND_*` (`MODCOND_NOT_ITEM`: Link hasn't it; `MODCOND_ITEM_ON`: a mod item of his is on; `MODCOND_BLADE_FLAT`: blade `item` is flat, `MODCOND_BLADE_ANY` any of his), `ModCond_Check(cond, play)`, `ModCond_HalfDay` | `ModBossCond` | asked for no boss (no stage or BEATEN tests) |
| `ModRoom`, `MOD_SEAL_*`, `ModRoom_Init` ... `_Clear`, `ModRoom_Settled` | `ModBossRoom`, `ModBoss_RoomsSettled` | `ModRoom_Init`'s walk-in waits on the side gate |
| `ModActor_Spawn`, `_SpawnInRoom`, `_Find`, `_FindParams` (`MOD_FIND_DRAWN`), `_Alive`, `_ClaimUnique`, `_ClaimUniqueParams`, `_Persist`, `MOD_SPAWN_*` | `ModBoss_Spawn` and the rest | |
| `ModSpawns`, `ModSpawns_Spawn`/`_Update`/`_KillAll` | `ModBossMinions` | |
| `ModObject_Request`/`_Ready` | `ModBoss_RequestObject`/`_ObjectReady` | |
| `ModReward_Chest`/`_Drops`/`_Offer` | `ModBoss_SpawnChest`/`_DropSpread`/`_OfferItem` | |
| `ModNote_Song`/`_Talk`/`_CutsceneEnd` | `ModBoss_TakeSong`/`_TakeTalk`/`_TakeCutsceneEnd` | |
| `ModEvent_CanStartCutscene` | `ModBoss_CanStartSideCutscene` | the gate before its `ModBossCs_Begin` |
| `ModEvent_ReadyLink(play, allow)` | `ModBoss_ReadyLinkAllow` | and no boss fight on: a cutscene begun on a frame of its own choosing (Link walked up) |
| `ModEvent_CanStartTelescopeCutscene(play)` | | a cutscene begun while Link looks through a telescope (its `cam.noHold` set: he stays at it), where `ModBoss_CanStartCutscene` says no: no fight, no other cutscene or camera, time moving, no scene change |

The cutscene director (`ModBossCs`, `ModBossCsGate`, `ModBossCam`) keeps its name: it's the same for both. What stays
a boss's alone: the fight, its rules, the encounters, `ModBossSave`, the heart container and the blue warp.

### The general names, for enemies

`src/mod_enemy.h` brings in the kit's fighting pieces for an enemy. Their functions and constants are defined under
the general names (`src/mod_boss_combat.h`, `src/mod_boss_link.h`, `src/mod_boss_terrain.h`, `src/mod_boss_rules.h`,
`src/mod_boss_show.h` and the overlay kits); a boss reads them under its own, the macros of `src/mod_boss_names.h`. The
types keep the boss names, the general ones `mod_enemy.h`'s typedefs of them (as for events). Its own few are an
overlay kit, compiled into each enemy that includes `src/kit/mod_enemy.inc.c`.

| General name | A boss's name for it | What's an enemy's own |
| --- | --- | --- |
| `ModHurt`, `MOD_HURT_*`, `MOD_SRC_*`, `ModHurt_Read`, `ModHit_Source`, `ModHurt_SetBody` | `ModBossHurt`, `ModBoss_HitSource`, `ModBoss_SetHurtBody` | |
| `gModDamageTable`, `MOD_DMG_*`, `MOD_DMGEFF_*`, `MOD_AC_DMGFLAGS*` | `gModBossDamageTable`, `MODBOSS_DMG_*`... | its own copy of the lines in its overlay |
| `ModHealth`, `MODHEALTH_*`, `ModHealth_Init`, `_TakeHit`, `_Hurt`, `_Update`, `_Fraction` | `ModBossHealth` | `ModHealth_InitEnemy`: damage, not blows, never held for a boss's cutscene |
| `ModStatus`, `MODSTATUS_CANT_ACT`, `ModStatus_Init`, `_Apply`, `_Update`, `_Draw` | `ModBossStatus` | |
| `ModParts`, `MOD_PART_*`, `ModHitbox`, `MOD_HITBOX_*`, `MOD_ELEM_*` | `ModBossParts`, `ModBossHitbox` | |
| `ModHit`, `ModStrike`, `MOD_REACT_*`, `MOD_HIT_*`, `MOD_GUARDFX_*`, `MOD_STRUCK_*`, `ModGrab` | `ModBossHit`, `ModBoss_Strike`, `ModBossGrab` | |
| `ModAttacks`, `ModAttack`, `MOD_ATK_*`, `ModMove`, `ModStep`, `MOD_STEP_*`, `MOD_LUNGE_THROUGH` | `ModBossAttacks`, `ModBossMove` | |
| `ModWarn`, `MODWARN_CLEAR`, `ModGlint`, `ModLobs`, `MOD_DEFLECT_*`, `ModHazards`, `MOD_HAZARD_*` | `ModBossWarn`, `ModBoss_Glint`, `ModBossLobs`, `ModBossHazards` | |
| `ModHitStop`, `ModDeath`, `MODDEATH_EV_*` | `ModBoss_HitStop`, `ModBossDeath` | `ModEnemy_Die`: the game's death at once, a drop, its flag, the room's clear |
| `ModSteer`, `MOD_STEER_*`, `ModSteer_CanStandAt`, `ModHome`, `ModTarget`, `MOD_TARGET_*` | `ModBossSteer`, `ModBoss_CanStandAt`, `ModBossHome`, `ModBossTarget` | `ModEnemy_Notices`: in range, in front, in sight, not hidden |
| `ModTrail`, `ModWaterFx`, `ModFx_DustRing`, `_Explode`, `_Splash`, `_DrawFlame`, `_Fire`, `_Smoke`, `_Puff`, `_Vanish` | `ModBossTrail`, `ModBossWaterFx`, `ModBoss_DustRing`, `_Explode`, `_Splash`, `_DrawFlame`, `_SpawnFire`, `_Smoke`, `_SmokePuff`, `_Vanish` | |
| | | `MODENEMY_PARAMS(drop, flag, how)` (`MODENEMY_STAY_SWITCH`, `_STAY_PLACE`, `_NO_DROP`, `MODENEMY_OWN`), `ModEnemy_SetHidden` (the Lens) |

### Conversations

`src/mod_talk.h` (its code the overlay kit `src/kit/mod_talk.inc.c`, which an actor that talks includes once, after
its own header: [A person](#a-person)).

| Name | What it is |
| --- | --- |
| `ModTalkLine`, `MODTALK_END`/`_SAY`/`_ASK`/`_IF`/`_GIVE`/`_TAKE`/`_PAY`/`_FLAG`/`_EVENT`, `MODTALK_DONE`, `MODTALK_ANY` | A line of a conversation's table, what it does and where it goes |
| `ModTalk_Init(talk, lines, conds, flags)` | From Init: its table, its `ModCond` and `ModFlag` lists |
| `ModTalk_Update(talk, play, actor, radius, start)` | Every frame from its update: `MODTALK_STATE_IDLE`, `_TALKING`, `_EVENT` or `_ENDED` |
| `ModTalk_Prime(talk, play, actor, start)` | Its first box found (past the IFs from `start`) and set as the actor's `textId`, for a talk Player begins at once (the voice's): false with none |
| `ModTalk_Pick(talk, textId)`, `MODTALK_TEXT_PICKED` | The text the actor picked (a game person's own line by name, `MOD_GAME_TEXT_*` plus the day, form or mask), set every frame no conversation is on; a SAY or ASK line whose text is `MODTALK_TEXT_PICKED` shows it |
| `ModTalk_End(talk, play, actor)` | From Destroy: its own box closed, Link's talk with it let go |
| `ModTalk_Event(talk)`, `ModTalk_Go(talk)` | At an EVENT line: its step, and going on |
| `ModTalk_Choice(talk)`, `ModTalk_On(talk)`, `ModTalk_Shown(play)` | The last answer; a conversation on; what Link showed at the item prompt |
| `ModTatl_SetHint(actor, hint)`, `ModTatl_Say(play, text)` | Tatl on any actor (`src/mod_boss_show.h`; a boss's `ModBoss_SetTatlHint`, `ModBoss_TatlCallOut`) |

### Hours and shops

`src/mod_schedule.h` and `src/mod_shop.h` (their code the overlay kits `src/kit/mod_schedule.inc.c` and
`src/kit/mod_shop.inc.c`, which an actor includes once, after its own header and, for a shop, the conversation kit: [A
person with hours](#a-person-with-hours), [A shopkeeper](#a-shopkeeper)).

| Name | What it is |
| --- | --- |
| `ModScheduleLine`, `MODSCHEDULE_DAY_1`/`_2`/`_3`, `_EVERY_DAY`, `_ANY_SCENE`, `_ANY_ROOM`, `_HOME`, `_ALWAYS` | A stretch of a person's hours: days, from, to, scene, room, doing, path, test |
| `ModPath`, `MODPATH(points)`, `MODPATH_FROM_HOME(points)`, `MODPATH_SCENE(n)` | A path: the actor's own points (in the world, or from its home), or the scene's own path n |
| `ModSchedule_Init(sch, lines, count, conds, paths, play, actor)` | From Init: its table, tests and paths; placed (or hidden) at once |
| `ModSchedule_Place(sch, play, actor)` | Every frame from its update: where the clock says, or away (no draw, no lock-on) |
| `ModSchedule_Line`, `_Here`, `_Doing`, `_Walking`, `_Yaw` | The line that holds, whether it's here, what it's doing, walking, the way it faces |
| `ModSchedule_Now(lines, count, play, conds)`, `ModSchedule_NowIn(..., room)` | The line that holds now (a pure query), `MODSCHEDULE_AWAY` if none |
| `ModShopItem`, `ModShopTexts`, `MODSHOP_NONE`, `MODSHOP_STOCK_MAX`, `MODSHOP_LINES(count)` | An item of a stock; the shopkeeper's own boxes; the table's room |
| `ModShop_Init(shop, lines, first, stock, count, texts, conds, flags)` | From Init: its lines filled into the conversation's table; its welcome's line |
| `ModShop_Update(shop, play, talk)` | Every frame before `ModTalk_Update`: what's on offer, where each answer goes, its counter's objects |
| `ModShop_Draw(shop, play, actor, at, yaw)` | From Draw: what's on offer standing on its counter |
| `ModShop_Item(shop)`, `ModShop_Offered(shop, i)`, `MODSHOP_CHOICE_BUY`/`_NEXT`/`_LEAVE` | The item it's offering; whether one's on offer; an item box's three answers |

### What check.sh enforces

Each step of `scripts/check.sh`, the script behind it and what it fails on is [how-it-works.md](how-it-works.md),
"Checking changes without a ROM"; each checklist above says which of them catch its thing. The allow-lists in its
scripts (`ALLOWED`, `REVIEWED`: today's exceptions) only shrink, and a size budget is raised only on purpose, in its
own line, saying why (the same place).
