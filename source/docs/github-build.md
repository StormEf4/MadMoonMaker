# Building the mod on GitHub (nothing to install)

> **From an earlier mod.** This page came with the kit from the mod it was first made for, and keeps its examples in
> plain words: where it speaks of the first, second or third boss, the Moon's fight, the companion, the charm, the
> truck, the flyer, the gathering, the march or the fire power, those were that mod's and aren't in this kit; the
> kit's pieces and the rules it shows are. ([CLAUDE.md](../CLAUDE.md) is the kit's own summary of the rules.)

GitHub can build the mod for you on its own servers. You get a small patch file (`.bps`) and the mod's patcher, and you
make the game in your web browser from your own ROMs. You need a GitHub account with access to this repository and
three games: your **Majora's Mask** (US 1.0) ROM, which the build needs, and your **Ocarina of Time** (US 1.0) and
**Super Mario 64** (US) ROMs, which the mod takes a few pieces from (the patch holds none of their bytes: the patcher
takes them from your copies).

## One-time setup

**1. Put your ROMs online privately.** Upload them to Google Drive or Dropbox. A `.z64`, `.n64` or `.v64` file works, or
a `.zip` containing one. `.7z` and `.rar` don't work.

**2. Get a share link for each.**
- **Google Drive:** right-click the file, then choose **Share** > **Share**. Under *General access*, choose **Anyone
  with the link**, then click **Copy link**.
- **Dropbox:** hover over the file, click **Share**, then **Copy link**.

**3. Give the links to GitHub as secrets.** On the repository page, go to **Settings** > **Secrets and variables** >
**Actions** and click **New repository secret**, once for each ROM (below).

Click **Add secret**. GitHub never shows secrets in logs or to other people, and pull requests from other people's
forks can't read them.

## The secrets

| Name (exactly) | Link to | Without it |
| --- | --- | --- |
| `ROM_URL` | your Majora's Mask ROM (the North American 1.0 release) | Nothing builds. |
| `OOT_ROM_URL` | your Ocarina of Time ROM: the US 1.0 release (not 1.1, 1.2, a GameCube or Virtual Console one) | The build, the patch and the play test are the same and stay green; the job **OoT and Mario 64 parts** goes red saying the secret isn't set, as the run didn't check the mod's Ocarina of Time pieces against the game or play them. |
| `SM64_ROM_URL` | your Super Mario 64 ROM: the US release | The same, for the mod's Mario 64 pieces. |

- The build reads no other names. A link is never printed: the build's messages name the secret, never what's in it,
  and one that isn't a web link (`https://...`, no spaces) is refused before anything is fetched
  (`tools/test_download_rom.py` tries each way a fetch can fail).
- Each ROM is downloaded into the GitHub machine's temporary folder, outside the checkout, and said by name and
  version only ("Ocarina of Time, US 1.0 (the exact dump)"). Ocarina of Time and Mario 64 must be the exact dumps the
  mod's pieces are read from (each is checked by its sha1): another release is refused, saying what it is and which
  one the mod needs.
- With them, the build checks every piece's program against your ROMs, fills a copy of the game as the patcher
  would (the copy stays on the machine) and plays that. Every file it uploads but the play test's pictures (opt-in) is
  scanned first for any run of a piece of those games: a hit in the patch's files fails the build before they're
  uploaded; a hit in the play test's withholds its files and its summary ("What happens to your ROMs").
- The patch and the patcher are the same with or without them: you always need the three ROMs to make the game
  ("Making your game" below), whatever secrets the run had.

## Building

1. Open the repository's **Actions** tab, click **Build patch** in the list on the left, then click **Run workflow**
   on the right.
2. Click the green **Run workflow** button.
3. Wait about **15–25 minutes**. Refresh the page; a green check mark means it's done.
4. Click the finished run. Under **Artifacts**, download **mm-mod-patch** and unzip it. Inside are
   `mm-mod.bps` and the `patcher` folder (which holds a copy of the `.bps` too, and
   `Instruction-Booklet.html`, the player's manual as it stands in that build).

Each time the mod is updated, run the workflow again to get a new patch. The setup doesn't need repeating.

Leave **Trial build** unticked for the game itself (see below). **Play test** is ticked by default: once the patch is
uploaded, the run plays the ROM it built in an emulator for a few minutes and says whether it worked (see below).

## Making your game

**In your web browser (the easy way).** Open `patcher/mm-mod-patcher.html` (double-click it). Drop four files on the
page, or click **choose them**: `mm-mod.bps` and your three ROMs (any names, `.z64`, `.n64` or `.v64`, or
zipped). Click **Make the game** and save `mm-mod.z64`, then open it in your emulator. Nothing is uploaded:
it loads Python into the page once (from cdn.jsdelivr.net) and runs on your computer.

**Or with Python** (3.9 or newer): put the three ROMs in the `patcher` folder, beside `mm-mod-patcher.py` and the
`.bps` (its copy is there already), then double-click `Patch-Windows.bat` on Windows or run `python3 mm-mod-patcher.py`
in that folder. It writes `mm-mod.z64` there. `patcher/HOW-TO-PATCH.txt` says the same, and what each of its
messages means.

- The game may be larger than the original's 32 MB (up to 40 MB): an emulator or flash cart that takes 64 MB ROMs
  takes it. Running the patcher again gives the same file.
- It checks each ROM by its sha1 and says what a file is when it isn't the one it needs. The patch alone, in any BPS
  patcher (such as [Rom Patcher JS](https://www.marcrobledo.com/RomPatcher.js/)), gives the game without its Ocarina
  of Time and Mario 64 parts: the game says so where one is needed.
- Use the patcher from the same build as the patch: it reads the fill's format 2 (fillkit's `FORMAT_VERSION`, which
  the Temple of Time's rooms need), and one of another build's format refuses the patch by name, never half-fills it.

## New files

A new save file starts as the plain game starts (its own opening, in the kit), and save files you already have aren't
changed. A mod that starts its own story on a new file says so in its README.

## A trial build

Tick **Trial build** to get a **test build** instead: the same mod with a trial scene of the mod's own added, and a door
to it, so the kit's scenes can be play-tested in a real ROM before any is part of the game. Nothing of the trial is
kept in the repository: the build writes it into its own temporary copy (`tools/kit.py trial`) and throws it away
(building one yourself: docs/adding-things.md, "Trying a scene in a real build").

- The patch is a different file under a different name: download **mm-mod-TRIAL-patch** and give
  `mm-mod-trial.bps` to the patcher in it with your three ROMs, as in "Making your game" (never mixed up with
  the normal patch). Keep it away from your real save files: it's for testing.
- The run's page (its summary) says what the trial has and **exactly where its door is**, worked out from your ROM's
  South Clock Town: a few steps in front of the Clock Tower's door, where a new file starts, on open ground and facing
  you. `trial.md` in the download says the same.
- Inside: the **Trial Dungeon**, six rooms, each its own colour and camera. The **entry** (stone): its dark passage
  behind you takes you back out of the door; a corridor north goes through a **dark loading hall**, and a **wooden
  door** in the west wall leads to the side chamber. The **puzzle** (green): step on the **floor switch** and the
  **gate** by the north wall rises while a short cutscene shows a **chest** appearing (a red rupee); behind the gate,
  a **shutter**. The **fight** (red): three **Keese** and the trial's **enemy** (a flame, the enemy template's: it
  notices you, closes in, warns of its bite with a ring of flames on the ground and bites; four sword blows kill it, in
  a puff, and it drops rupees and stays dead for the cycle); the shutter bars behind you until they're dead. The **side
  chamber** (blue): a shallow **pool**, a shutter north to the **boss room** (purple: the room boss template's
  fight, the shutter barred until it's beaten), a passage west to the **Trial Hall**, the scene a new scene starts as
  (`tools/kit.py new-scene`), whose dark passage takes you back out of the door in South Clock Town, and a passage
  south to the **Trial Field**: outdoors under the **sky**, its light changing through the **day**, a **pond** with
  **flowing water** you can swim in, a strip of **ember paving** that flows, and a stone whose top **glows**; its dark
  passage takes you back out of the door too. On its grass, south of the ember strip, two **imported models** (made
  by a script, as a model made in Blender is brought in: `tools/kit.py new-model`): a **wooden crate** on your left as
  you come in, and on your right a **statue**, an object of the mod's own (a stone pedestal lighter at its top, a red
  banner with a gold ring and a notch you see through, a see-through blue gem over it). Both bob a little and turn to
  face you, as the prop template does, and you walk through them (a prop has no collision). Straight ahead past them,
  just before the ember strip (about 450 units in from the passage), two **skeletons** animated by the game's own
  skeletal animation (`tools/kit.py new-actor --skeleton`): on the left of the middle a **wooden puppet** (a rig built
  in Python) breathing and swinging its arms, waving its right arm every five seconds or so; on the right a **flower**
  (made as in Blender, with an armature: its skeleton an object of the mod's own) whose stem sways and bends, its
  leaves flapping, nodding its petal head every few seconds. Both turn to face you, their heads first, and stop dead
  in a time stop. On the pause screen's map, Link's face is on **Clock Town** in the
  dungeon and the field, and nowhere in the Trial Hall.
- In the middle of the **Trial Hall**, a **person** (a villager in blue: `tools/kit.py new-actor --kind npc` as it
  comes). Talk to it with **A**: a question with three answers. **Got a gift for me?** hands you a **red rupee**, held
  up with its fanfare, once a cycle; **Look at this!** asks to see something (press a C button: a mask is only looked
  at); **Just saying hi** ends it. Target it and press **C-up** for Tatl's hint.
- In the **Trial Hall**'s west half, behind a counter of two stone blocks, a **shopkeeper** with hours (`tools/kit.py
  new-actor --kind npc --schedule --shop` as it comes, the mod's flyer keys added to its stock). **From 6:00 to
  12:00** it sells: talk to it across the counter with **A**, and it offers its items one at a time, each with **I'll
  buy it**, **Something else** and **No thanks**: a **Red Potion** (20 Rupees, for an empty bottle), **ten arrows**
  (10, for a quiver with room), a **Piece of Heart** (50, sold once ever) and the **flyer keys** (10, its icon on
  the counter); what it has stands on the counter, turning. "You can't carry any more" or "you haven't got enough"
  when you can't buy. **From 12:00 to 18:00** it walks out from behind the counter and up the hall's east side ("I'm
  closed now"), **from 18:00 to midnight** it stands by the way in, and **after midnight** it's gone until the
  morning: the Song of Double Time shows each.
- The trial's **ocarina song**, the **Trial's Air**: its **teacher** (a pale flame) stands a few steps in from the
  Trial Field's way in. Talk to it: its text shows the notes (**A, C-Up, C-Left, A, C-Up, C-Left**, unless the mod's
  own songs clash with them: then the first of a few others they leave, which the run's summary names) while the melody
  plays on the ocarina, and you've learned it. Play it on your ocarina (C-Right) anywhere the Song of Soaring works:
  the correct chime, the ocarina put away, and a **white fade to South Clock Town**.
- In the Trial Field, a **runner** (a flame for now) on the grass west of the way in: talk to him and, as his box closes,
  the game's **timer** comes up (30 seconds) with your **score** under it; run north across the ember strip to his
  **mark** (a green flame) before it runs out for a reward (rupees), your best score kept on the file. While **The
  World** has time stopped the timer stands still. Talking to him begins a quest, **The Trial Run** (the notebook's
  jingle and **QUEST LOG UPDATED** in the middle of the screen), and winning finishes it.
- **Its sounds:** the **chime** as the puzzle's chest appears is the trial's own (three notes rising on a **bell**
  made by the mod's tools), in place of the game's: a sound effect of the mod's own on an instrument of the mod's own
  soundfont, which is loaded with the game's sound effects as the game starts.
- **Locally**, with your ROM set up: `scripts/trial.sh` (or `scripts/playtest.sh --trial-scratch`) copies the checkout
  outside itself (`${TMPDIR:-/tmp}/mm-mod-trial-$USER`, or `--dir`; never inside the checkout, which it refuses), with
  no `.git` so nothing can be committed from it, builds the trial there (`MOD_TRIAL=1 scripts/build.sh`, incremental:
  the decomp's build comes with the copy), plays the trial route (`--seed`, `--only`, `--repeat` passed through) and
  brings back only its report into `out/trial/` (`playtest.json`, `playtest.md`, `verdict.txt`, `trial.md`), then
  removes the copy (`--keep` leaves it). With `scripts/measure.sh` (the normal route and the memory), the local stand-in
  for both CI runs: run both before a CI round.

## The play test

With **Play test** ticked (the default), every build also **plays** the ROM it just made, in an emulator on the same
GitHub machine, with no window and no sound, and reports what happened as numbers and pass or fail. Nobody has to
play-test a build by hand to know it boots and doesn't crash.

- **What it plays.** The game with every piece of Ocarina of Time and Mario 64 the run's ROMs allow filled, as the
  patcher fills them (with all three secrets, the whole game; with `ROM_URL` alone, the game the patch alone makes).
  It starts the game, presses Start on the title screen, makes a new file (a one-letter
  name) and opens it, watches the mod's prologue in Majora's Lair to the end (closing its text box), arrives in South
  Clock Town at dawn of the first day, waits for Tatl's lines and closes them, walks a few steps and back, checks the
  game found the pieces of Ocarina of Time and Mario 64 the ROM has filled (its own record of them, against the ROM's
  fill table), then goes to North,
  East and West Clock Town, the Laundry Pool, Termina Field and back to South Clock Town, settling in each. In a
  **trial build** it walks to the trial's door instead, opens it, goes north through the Trial Dungeon's loading hall,
  steps on the floor switch with a time stop raised (nothing may happen until time moves) and waits for the chest (and
  listens for the trial's chime: its own sound, on the mod's own soundfont), goes through the shutter into the fight
  room and swings the
  sword at the trial's enemy until it's dead (it checks the blows landed, the enemy died, its rupees appeared and its
  flag was set); then the enemy kit's own pieces on two more of the template's enemies there: the one only the Lens
  of Truth shows has the Lens's flag and isn't drawn, the other stands still in a time stop mid-chase, walks on to
  where it last saw Link and then home behind the Stone Mask (and notices him again without it), is stunned by a Deku
  Nut (blue, standing still: each nut's burst noted against where it was, a nut that bursts off it a skip its notes
  name), hurt by a bomb's blast and killed, its place flag set, the hidden one killed too and neither there when the
  room's entered again (and the place flag's one back after the Song of Time); then visits the Trial Hall and the Trial Field, where it finds the imported models (the statue's
  object loaded, the crate and the statue there) and the skeletons (the puppet's and the flower's animations moving
  on, each playing its second animation once and going back to its first). Between, it comes back into the puzzle room
  to find the event solved (its chest there, nothing run again, and the stone block a place line adds once the event's
  place flag is set).
- **The trial's person.** In the Trial Hall it locks on to the person with Z from past the kit's get-item range (300)
  and talks to it: its question answered with the second choice (the cursor moved, not the first), its gift held up (the
  get-item's text) and in hand once Link is free, its flag set; asked again, its answer for a gift already given; then
  an item shown at the game's item prompt (the test masks' Romani's Mask on C-left) and its answer for one, B there and
  its answer for nothing; B on its question (nothing: only A answers a choice); Tatl's hint on it (Z and C-up); and A
  in a time stop (no box). After the shop, the red potion's bottle shown (only looked at), and after the Song of Time
  its gift again.
- **The trial's shopkeeper.** It enters the Trial Hall again at 9:00, talks to the shopkeeper across its counter and
  buys a Red Potion (the rupees down by 20 and a bottle holding it), is refused the arrows (the debug save's quiver is
  full), buys the flyer keys (their pouch flag set); finds the counter's three models' objects loaded; with the
  wallet written empty, is told it hasn't enough for the piece of heart; with it written to 100, buys the heart (a
  piece more once its get-item's text is read) and goes round the stock with "Something else" (the heart gone from
  it), is told it can't carry a second set of keys, and says "No thanks" (Link free at once); then moves the clock as
  the Song of Double Time does and looks for the shopkeeper on its walk at 15:00 (talked to there: "I'm closed now",
  the shopkeeper standing still while the box is up and walking on after), at its evening spot at 20:00 and gone at
  1:00, and enters the hall at 9:00 again to find it back at its counter. After the Song of Time, the heart is still
  never on offer (sold once ever).
- **The trial's song.** In the Trial Field it plays the song's notes before its teacher (nothing: free play's staff
  stays up), walks up to the teacher and talks to it (the song learned, its melody playing until the box is closed
  early with B), takes out the ocarina, plays the song's notes one by one and waits for its warp to South Clock Town.
  Then the song in the Astral Observatory (its restriction refuses Soaring: the error and the staff again, no warp),
  on Deku Link's pipes in the Trial Field (the warp), and inside a scarecrow's song written into the save (all eight
  notes: the game's song, not the mod's; the six alone: the mod's song once the kit has held it, then the warp).
- **The trial's minigame.** Back in the Trial Field it talks to the runner and lets a run run out (his loss's box, the
  timer off, no reward or best), then with the wallet written empty begins another: the timer stands still under The
  World, the **journal** (the mod's own pouch item, `ITEM_MOD_JOURNAL`, put on C-Down) shows the quest's step and holds
  Link still under the stick (A closes it, and B), the Song of Double Time is refused with the game's own box, the
  flyer's keys grey out on C-Left, and at his mark the quest and the best score are read back from the save and the
  reward his rewards give that score is counted into the wallet, the keys enabled again, and the journal says no quest
  is under way (and does nothing pressed under a box). Then a run left by a warp to South Clock Town (the timer off on
  arrival, his offer again back in the field) and a game over mid-run (back in the field, the timer off and the keys
  enabled).
- **The trial's two bosses** (the boss templates, `tools/kit.py new-actor --kind boss` and `--kind room_boss`, as
  they come). In the Trial Field it plays the Song of Storms (the field boss comes only with it, so the field's other
  steps never meet it), puts Link in front of it and presses A for its intro, its camera never under the ground; then
  its theme, Link put past its wall of fire and brought back inside, each of its two phase lines crossed (its health
  written just above each, then sword blows; the theme changing at the first), and its defeat through its cutscene: its
  flag for the cycle set, and the song bringing nothing after. Then through the side chamber's shutter into the Trial
  Dungeon's **boss room**: the room boss's walk-in, the shutter held while it's sealed, its Keese spawned and claimed,
  the room's clear held through the fight and given only after its defeat and its theme's end, its heart container
  (a heart more), its chest, its blue warp back to where Link came in, and on a later visit nothing to
  fight and the room still cleared.
- **The Master Sword.** In the Trial Field, on the grass east of its middle between the ember strip and the pond, the
  trial puts the one piece of Ocarina of Time it uses as a proof: its Master Sword (a prop of the trial's, `tools/kit.py
  new-actor --foreign`, drawing a model the patcher took from your Ocarina of Time ROM). The run checks its object
  loaded and its bytes in the game's memory the piece's own (by their sha1), and walks its display lists as the
  console would read them. Without `OOT_ROM_URL` the run plays the game the patch alone makes: those two steps are
  named skips, and a third checks that game refuses the sword quietly instead (no sword, nothing broken); locally,
  `scripts/playtest.sh --route trial --rom` the hollow ROM (`decomp/build/n64-us/mm-n64-us-compressed.z64`) does the
  same.
- **Colossus mode.** Still in the Trial Field it gives Link the third boss's head on C-Left and presses it in the
  field's open middle: the colossus rises with Link hidden and carried inside it, walks with the stick, goes round the
  pond to the trial's enemy in the far corner and stomps on it (it must be struck), then the head's button again puts
  Link back on his feet, free and seen.
- **The Song of Time.** Last in a trial build, it plays the Song of Time (Yes to its question) and waits for the dawn of
  the first day: the trial's place flags each as their lifetimes say (a cycle's cleared, a kept one kept), then each
  kit again: the puzzle room on the new day (Link written human: the file comes back Deku, who presses no switch) with
  the switch up and no chest or block, solved again.
- Either route ends with the **memory route**: Clock Town's four parts on the second and third days and the Milk Bar at
  night (the scenes the game gives the most room to objects), then the mod's heaviest moments: the first boss burning
  the town, at his camp, in his flyer and out of the lower arena, his statue with the Giants walking, the second boss's
  storm on top of that, Link's flyer, and Link as the third boss's colossus, alone and with the Giants walking. Each is
  set up as the save keeps it (the clock, the first boss's stage, a flag, the keys or the head on C-Left) as the screen
  fades on the way in (so the place it leaves doesn't react to it), and measured for a while.
- **How.** It doesn't count frames or press buttons blindly: each step waits on the game's own state (the file
  select's menus, the scene, the room, where Link is, the text box, a flag, an actor) with a time limit, and a step
  that runs out says what it was waiting for and what it saw instead (writing one: docs/adding-things.md, "A step in
  the play test"). Its controller is the emulator's, set by the script.
- **What fails it:** a **crash** (where in the code, by function name, and why: "a TLB miss on a load at
  EnStory_Prologue+0x1C4, bad address 0x00000008"), a **hang** (no frame for 30 seconds, or the game's frame count
  standing still), **no draw** (no frame while the game's frame count still goes up: a display list overflowed its
  buffer, so the game draws nothing), a **place not reached** (a door that didn't open, a warp that didn't arrive),
  **Link never free** after arriving somewhere (held, or a cutscene that never ends), a step's **time limit**, a
  corrupt heap, or **memory under its floor**: the actors' memory keeping less than 64 KB in one free block anywhere
  on the route, or the objects' memory running over (docs/how-it-works.md, "Memory").
- **Where to look.** The run's page (its summary) has a table: each step, pass or fail, how long it took and what it
  saw, then the memory left at each place (the actors' heap, its largest free block, the object space, the number of
  actors), the audio heap's lowest (its room past the sample buffers, the room its permanent part has, the sample
  buffers it got), then the memory route's moments (each one's lowest, and the mod's biggest overlays loaded then) and
  the **headroom**: how far the lowest largest free block stayed above the 64 KB margin. The **playtest-normal** (or
  **playtest-trial**) artifact holds the same as `playtest.json` and `playtest.md`. The run also has a job of its own,
  **Play test**: a red X there means the play test failed (or
  couldn't run), while **Build ROM and patch** and its patch stay green. The patch is uploaded before the play test
  starts, so a failing play test never holds the patch back.
- **Only numbers.** The play test publishes numbers and pass or fail only: no pictures, no game data (as the map
  survey). Your ROM and the modded ROM stay on the temporary machine. Its files (numbers, summaries, verdicts) are
  scanned for any run of a piece of Ocarina of Time or Mario 64 before any of them reaches the run's page or an
  artifact; a hit withholds them all (and the pictures, if ticked), and the **Play test** job goes red saying so.
- **Pictures, if you want them.** Tick **Also upload the frames the play test looked at** (`play_test_frames`) to get
  a picture at each place it stopped (the **playtest-frames** artifact, kept 7 days). They're pictures of the game
  made from your ROM, so the option is off by default (a session ticks it only when you ask); keep them to yourself,
  never committed or published anywhere. That run uses a real video plugin (slower), and it also checks for a black
  screen while Link is free.
- **A rendered pass, numbers only.** Tick **Also play the route a second time with a real video plugin** to play the
  route again after the headless run with Rice's video plugin (about twice as long: some 4 minutes for the normal
  route): the screen's brightness at each place and a failure for a screen that stays black while Link is free, in
  its own section of the summary and the **playtest-render-normal** (or **-trial**) artifact. No pictures. A failure
  there is a warning on the run, never the **Play test** job's verdict (the headless run's): it's off by default
  until enough runs show it agrees with the headless one. With the frames ticked, that run is rendered already, so
  there's no second one.
- **A sweep of every scene, numbers only.** Tick **Also sweep every scene of the game's** (never with **Trial build**)
  to warp the ROM into each of the game's 102 scenes at noon on day 1 and at 22:00 on day 3 after the route, each
  arrival measured (the actors' heap, the object space, the display lists, colliders, soft sprites and the solid
  budget): its tightest in its own section of the summary and all of them in the **playtest-sweep** artifact (about
  3 minutes). A failure there (a scene not reached, a crash, the object space run over) is a warning on the run,
  never the **Play test** job's verdict.
- **If it can't run** (the emulator's packages didn't install on GitHub's machine), the build and its patch are as
  before, and the **Play test** job says it couldn't run.
- **Locally**, with your own ROM built: `scripts/playtest.sh` (`--route trial` in a trial checkout, `--render` for the
  rendered pass, `--frames` for pictures); it needs `sudo apt-get install libmupen64plus2 libmupen64plus-dev
  mupen64plus-rsp-hle` on Ubuntu 24.04 (and `xvfb mupen64plus-video-rice libgl1-mesa-dri` for `--render`). `scripts/playtest.sh --selftest` checks the harness itself without a ROM, on a tiny test program of the
  mod's own; the **Check** workflow runs it on every push.

## Memory

Every build also says how much memory it leaves the game, read from the build itself (its map: numbers only). The
run's summary has **Memory: the RAM this build leaves**: the code, dmadata and the system heap against the original
game's, how much less every scene has for its actors than the original game (almost all of it the mod's own code,
which is in memory all the time: the figure is the build's memory report's, its budgets `tools/mod_memory.py`'s), what
each kind of scene has left for its own files and its actors, and the size of each of the mod's actors as loaded. The
same numbers are in `memory.json` in the patch's artifact.

- **The Memory job** goes red when the build is under its floor: the memory the play test measured, less the 64 KB
  margin it keeps, is all the mod's code may grow by. A trial build's floor is that less the trial's own room
  (`TRIAL_ROOM`), as its play test's is. The patch and **Build ROM and patch** stay green.
- Until the play test's numbers have been read in once (the floor's own measurement, `tools/mod_memory.py`), there's
  no floor and the Memory job is always green; the play test's own floor (64 KB free in the actors' memory) holds
  from the start.
- To set or update it from a run (only ever this way, never a number by hand): download **mm-mod-patch**
  (for `memory.json`) and **playtest-normal** (for `playtest.json`) from the same run, then `python3 tools/mod_memory.py --measured playtest.json memory.json`
  prints the `MEASURED` block for `tools/mod_memory.py`. It takes only a run whose play test measured every moment of
  the memory route with every step passed (failing under the 64 KB floor is the one failure it accepts: that run still
  says how far short the margin is; a step skipped as not for the ROM played, such as a moment of Ocarina of Time's
  pieces on a ROM without them, counts as neither), and only two files of the same build (it compares their code sizes); for any
  other run it says why and prints nothing. The heaviest moments come last, so a run cut short would leave the budgets
  too generous. A change that adds code measures again (a CI run, or `scripts/measure.sh` below, read in this way).
- **Or locally**, with your ROM: `scripts/measure.sh [--runs N] [--load] [--build] [--out DIR]` (default 3 runs into
  `out/measure`) reads the map with `tools/check_memory.py`, plays the normal route N times (a fresh seed each), then
  runs `tools/mod_memory.py --measured` over every run's `playtest.json` and its `memory.json`: a refused run is
  skipped with its reason, the lowest of the rest is taken (each moment its own lowest of them), each moment whose
  lowest differs between runs is printed with its range, and it says whether the budgets would change ("unchanged:
  nothing to paste" or "changed: paste the block over `MEASURED`"). It refuses a trial checkout, a build that's missing, stale (a source newer than the ELF:
  `--build` rebuilds); its `run` says "local run, commit ..." (and "with uncommitted
  changes" when the tree has them). The CI run on the push still confirms a local measurement (its Memory job and
  the play test's floor).

## If the build fails

A red X means something went wrong. Click the run, then the failed step, to see the message. The **build-log**
artifact holds the full details.

| Message | Fix |
| --- | --- |
| `the ROM_URL secret is not set` | Do step 3 of the setup. The name must be exactly `ROM_URL`. |
| `the ... link isn't a web link` | The secret it names holds something that isn't a web link: copy the share link whole, starting `https://`, with no spaces. (The link itself is never printed.) |
| `the ... download failed (...)` | The network failed, or the link's host: the words in brackets say how (never the link). Run it again; if it keeps failing, check the link in a browser. |
| `opened a web page instead of the ROM` | The file isn't shared publicly. Set it to *Anyone with the link*, or use a Dropbox link. |
| `the download failed (HTTP ...)` | The same: the link in the secret it names isn't shared with *Anyone with the link*, or the file is gone. |
| `not the North American (US) version` / `not an unmodified 1.0 dump` | The mod needs the US 1.0 Majora's Mask ROM. Upload that one. |
| `... should link to your Ocarina of Time (US 1.0) ROM` (or `Super Mario 64 (US)`) | That secret's link is another game, or a ROM already patched: the message says what it is. Link the right ROM. |
| `... The mod's pieces of Ocarina of Time are read from ...` | Another release of that game (OoT 1.1 or 1.2, say): the pieces are checked against one dump, whose sha1 the message gives. Link that one. |
| `.7z and .rar archives are not supported` | Upload the ROM itself, or a `.zip`. |
| **OoT and Mario 64 parts** red, `the OOT_ROM_URL secret isn't set` (or `SM64_ROM_URL`) | Not a failure of the build: its patch is complete. Add that secret to have the run check and play those pieces ("The secrets"). |
| `Leak scan: ...` (a piece named, with an offset and a hash) | A file to be published holds part of a piece of another game: the build fails before its upload, so nothing of the patch's is uploaded. It's the mod's bug, not your setup: report it. |
| `Play test: leak scan of its files` failed | A play test file (its numbers) holds part of a piece: the play test's files and its summary are withheld (the patch, scanned on its own, was already uploaded). The mod's bug: report it. |

## What happens to your ROMs

- The build downloads them onto a temporary GitHub machine, into its temporary folder, and the machine is deleted
  when the run ends. No ROM is stored in the repository, and none is ever published: the game the build fills from
  your ROMs to play-test stays on that machine.
- Only the `.bps` patch, the patcher, the build log, the memory numbers and the play test's numbers are uploaded (and
  the play test's pictures, only if you ticked that option); GitHub deletes them after 30 days (the pictures after 7).
  Each file but the pictures is scanned first for any piece of Ocarina of Time or Mario 64: a hit in the patch's files
  fails the build before they're uploaded, and a hit in the play test's withholds the play test's files, its pictures
  and its summary on the run's page. The pictures aren't scanned (they're pictures of the game made from your ROMs,
  which you asked for). The patch doesn't contain any of the games,
  which is why mods are normally shared this way. In a public repository, anyone with a GitHub account can download
  it.
- To stop GitHub using your ROMs, delete the secrets (`ROM_URL`, `OOT_ROM_URL`, `SM64_ROM_URL`) or stop sharing the
  files.
