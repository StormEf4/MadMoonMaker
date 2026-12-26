# MadMoonMaker: start here

MadMoonMaker is a dungeon maker for Majora's Mask and Ocarina of Time (N64, US 1.0) that anyone can use without code:
rooms on a grid, a 3D view as you build, chests, switches, torches, blocks, enemies, people who talk, items of your own
and a boss, then one button that makes the whole game, to play right in the browser, to save as a ROM for an emulator,
or to share as a small patch (`.bps`) players put on their own copy. It was built from December 18, 2026, on the mod kit in this folder's parent (`source/`). This page is what
someone new needs to carry on: where it stands, where everything is, how to set up a fresh machine, what its owner
decided, and what's left.

Read this, then `maker/CLAUDE.md` (the maker's rules), then `source/CLAUDE.md` (the kit's rules, which still hold
inside the maker's runtime).

## Where it stands (December 26, 2026)

- **Every phase of the plan is built**: 0 proof, 1 the kit split, 2 the runtime, 3 the data build, 4 the editor (with
  simple mode, "easy like Mario Maker"), 5 test-play in the browser, 6 the sample dungeon, tutorial, manual and site.
  After that: a polish round (menus, the room view, the boss door), a limits round (items of your own in chests, more
  of everything the maker capped itself) and a look-and-flow round (the Moonlit night look, Help as a drawer, Build's
  share step).
- **Templates** (Dec 21): four dungeon shapes to start from in the welcome (a dungeon of keys, a tower to climb, a
  sunken temple, a hidden grotto), each opened as a new project: maker/README.md, "The templates".
- **Every dungeon of both games** (Dec 22, and the nineteen smaller ones Dec 26): sixteen of Majora's Mask's and sixteen
  of Ocarina of Time's in the welcome's own tab, each read from the maker's own ROM when it's picked and built again of
  the maker's own parts, so all of it can be changed and it can be finished. maker/README.md, "The game's temples".
- **Parts that move** (Dec 26): gates and bridges on a switch, platforms that carry Link along a path, crystal and eye
  switches, guards that walk a beat and send him back, and rules that wait for the foes of one part of a room.
  maker/README.md, "Things that move"; maker/web/editor/README.md, "Simple mode: the parts that move"; the sample
  `projects/moves.json`.
- **The games' own things** (Dec 26): 92 parts that are the game's own actors with their own logic (lifts, boats, boulders,
  traps, ice, webs, plants, animals, treasure, town things), found by a search, each with its kinds, sizes and
  connections; and the dungeons have theirs back, where the games put them. maker/README.md, "The game's own things" and
  "The game's temples"; maker/web/editor/README.md, "Simple mode: the game's own things".
- **The game's own boss fights** (Dec 26): twelve of Majora's Mask's bosses and small bosses fought by their own actors,
  with their own logic, cutscenes, title and music (Odolwa, Goht, Gyorg, Twinmold, Majora, Igos du Ikana, both Gekkos,
  the Wizrobe, Gomess, Wart, a pirate leader), and each of its dungeons has its own back, the big ones in their own
  rooms. In the editor each has a tile and a page, and a big one's own room comes in at a click. maker/README.md and
  maker/web/editor/README.md, "The game's own fights"; the sample `projects/fights.json`.
- **Ocarina of Time's creatures and bosses by their own code** (Dec 26): forty-nine creatures and its ten bosses, each its
  own overlay from the player's Ocarina ROM with the numbers in it that differ made Majora's Mask's, in the palette and in
  its sixteen dungeons. maker/README.md, "Ocarina of Time's creatures"; maker/web/editor/README.md, "The enemies".
- **What Link begins with** (Dec 26): a project says what he has as its game begins, and each of the games' dungeons
  gives him what he'd have there. maker/README.md and maker/web/editor/README.md, "What Link begins with".
- **The opening** (Dec 26): the maker asks for the ROMs every time it opens; its own drawings are only for Skip.
  maker/web/editor/README.md, "The opening".
- **The controls** (Dec 26): two keyboard layouts and any key changeable, game pads, and Rosalie's Mupen GUI's own
  settings read in. maker/web/editor/README.md, "The controls".
- **Save as a ROM** (Dec 26): a whole game whose new file begins in the dungeon, in Clock Town or as the game does, with
  its progress kept as Link goes on. maker/README.md, "How its game begins".
- **Cutscenes** (Dec 21): a cutscene maker laid out like a video editor (a timeline of camera, words, moves, screen
  and sound tracks, the preview through the film's camera, a clip panel in plain words, eight recipes), played by the
  runtime's `En_Maker_Cutscene` on the boss kit's director; started by an event's spot, coming into a room or a door.
  Its animation library (every animation the game has for Link, 675 in groups, and each look's, 82, by plain names)
  and its rig (a mannequin of fifteen joints keyed over time in the editor, 20 ready poses, laid
  over any animation on Link and every look by the kit's new pose layer, `src/mod_pose.h`). Since Dec 22 a **puppet
  studio** (stop motion: the dolls posed by pulling their hands, feet and bodies, a picture at a time) and **190 ready
  animations** of the maker's own, from ways to stand about to epic flights, beams and power-ups with their flashes and
  sounds. Auras and beams of light aren't drawn in the game yet: that would be new drawing in the runtime.
  maker/README.md, "Cutscenes"; maker/web/editor/README.md, "Cutscenes"; the sample `projects/cutscenes.json`.
- **The game's models** (Dec 22): every model placeable as a thing or a person's look (1,726, about 790 whole ones and
  their pieces), drawn from the maker's own ROM in the picker, on the plan and in 3D; 45 enemies in place of six; the
  sample `projects/models.json`. maker/README.md, "The game's models"; maker/web/editor/README.md, the same.
- **Ocarina of Time's models** (Dec 22): its 1,363 beside Majora's Mask's, read from the maker's own Ocarina ROM, and in
  the built game filled in from each player's own (a violet crystal in each one's place without it). maker/README.md,
  "Ocarina of Time's models"; the test project `tests/ocarina.json`.
- **The Zelda look** (Dec 22): the whole app, the site and the player's page as "The temple and the map", and every tool,
  part and thing's picture the game's own model, drawn live from the maker's ROM (`web/editor/src/models/icons.js`).
- **Bosses and creatures of both games** (Dec 22), with attacks from one book of cards, both games' own walls, floors and
  music, and the games' own menus as the editor's look (Dec 23).
- **Version 0.1.0** (`maker/web/version.json`). A project is written for exactly one build of the runtime, whose id is
  `maker/out/runtime-id.txt` after a build.
- **The site is live** at https://stormef4.github.io/MadMoonMaker/ (GitHub Pages, from the public repository
  StormEf4/MadMoonMaker, branch `main`, folder `/`), the build of December 26 (preview 13b, with the app's .exe beside
  it): a newer one waits for the owner's word.
  The GitHub release isn't published yet: its notes are `maker/site/RELEASE.md`, and the owner fills in the form at
  https://github.com/StormEf4/MadMoonMaker/releases/new?tag=v0.1.0 (a cloud session can't push tags or make releases).
- **No real person has made a dungeon with it yet.** Everything is tested in headless Chromium and the desktop emulator
  (its pads made up); real browsers, real game pads, touch, phones and Rosalie's Mupen GUI itself are untried.

## This repository

One repository holds all of it (the owner's decision, Dec 26), and it's **public**:

| Folder | What's in it |
| --- | --- |
| `source/` | the mod kit at its root (a blank Majora's Mask that plays like the plain game), MadMoonMaker in `source/maker/`. Everything is changed here |
| the repository's root | the maker's built site, made by `source/maker/web/make-site.py` and served by GitHub Pages from `main`, folder `/`: no ROM bytes, no game frames. Never edited by hand |

It holds this maker only, the one of Ocarina of Time and Majora's Mask: the owner's other makers have repositories of
their own, and no code goes from one to another. Work is done on a branch; `main` is what the site shows, so it changes
only when the owner says so. "The kit's root", in the docs and the commands below, is `source/`.

## A fresh machine, step by step

1. **The ROMs.** Your own Majora's Mask, US 1.0, `.z64`, sha1 `d6133ace5afaa0882cf214cf88daba39e266c078`, and, for
   everything of Ocarina of Time's, your own US 1.0 of it, sha1 `ad69c91157f6705e8ab06c79fe08aad47bb57ba7`. Keep them
   outside the repository and check their sha1s. They never go into a repository, a site, a message or a log; only
   patches are published. Below, `$ROM` and `$OOT` are their paths.
2. **The kit:** from `source/`, `scripts/install.sh $ROM` (10 to 30 minutes: packages, the decomp at its pinned
   commit, a build, the play test's emulator and its first play). The ROM is copied to `decomp/` (git ignores it).
3. **The runtime:** `maker/build-runtime.sh --check`. It builds in a throwaway copy
   (`/tmp/maker-runtime`) and writes `maker/out/`: `runtime.z64` (never shared), `runtime.bps`, `runtime.json`,
   `runtime-id.txt`. The kit's root stays blank.
4. **Pyodide for the browser tests:** `cd /tmp && npm pack pyodide@314.0.8 && tar xzf pyodide-314.0.8.tgz` gives
   `/tmp/package` (rename it, say to `/tmp/pyodide-314.0.8`). The version is pinned in
   `maker/web/editor/src/kit/worker.js` with its hash.
5. **Playwright and Chromium** are already in a Claude cloud container (`require('playwright')` works anywhere). On
   another machine, `npm i playwright` and its Chromium. Headless Chromium needs `--use-angle=swiftshader
   --enable-unsafe-swiftshader` for WebGL (the 3D view and the emulator); the tests pass them.
6. **The emulator files** for test-play (EmulatorJS 4.2.3 and its mupen64plus_next core) come from npm the first time
   `maker/web/emulator.py` runs (the page builders call it), checked by sha512, cached in `maker/web/.cache/`.

A cloud environment that allows the package managers reaches everything above: npm, PyPI, GitHub and Ubuntu's packages.
A new container installs again.

## Testing

Run from the kit's root (`source/`), with `$ROM` as above and `PY=/tmp/pyodide-314.0.8`. With `MOD_OOT_ROM=$OOT`
exported too, each one that knows Ocarina of Time's models tests them; without it those cases are skipped.

| Command | What it tests | Time |
| --- | --- | --- |
| `maker/build-runtime.sh --check` | the runtime builds and every kit check holds inside it | minutes |
| `MAKER_ROM=$ROM python3 -m unittest discover -s maker/tests` | the format, the game's rooms, the meter, cutscenes, previews, test builds, how a game begins, and every dungeon of both games converted | ~5 min |
| `python3 maker/test_makerkit.py` | makerkit without a ROM | <1 s |
| `python3 -m makerkit schema --check schema` (from `maker/`) | the format's schema matches makerkit | <1 s |
| `node maker/web/editor/test-editor.js --rom $ROM --pyodide $PY --out maker/out --work /tmp/ed` | the editor: every sample, its patch byte for byte the command line's, then each `tests/<part>.js` (32) | ~15 min |
| `node maker/web/test-page.js --rom $ROM --pyodide $PY --out maker/out` | the build page | ~1 min |
| `node maker/web/test-play-page.js --rom $ROM --out maker/out` | the player's page | ~1 min |
| `node maker/web/test-site.js --out maker/out --pyodide $PY` | the site: every page, link and license | ~1 min |
| `node maker/web/windows/test-exe.js --site DIR` | the Windows app, under Mono (`apt-get install mono-mcs mono-runtime`): the site's folder in it and beside it, its address, and that it ends with its last page | ~1 min |
| `maker/test.sh` | every sample played in the desktop emulator, step by step, and the core sample as a test build and as a game that begins in it and in town | ~5 min |
| `maker/smoke.sh` | Link put in every room of every sample and template (53 rooms), or of the projects named (`tests/ocarina.json`); the games' dungeons when their files are named (506 rooms: maker/README.md, "The game's temples") | ~50 s, ~80 s, ~9 min |

`maker/test.sh` and `maker/smoke.sh` run alone: under another test's load the play test's timing slips (a walk misses
by a frame). Nothing runs in CI: the kit's workflows are in
`source/.github/workflows/`, where GitHub doesn't run them.

The dev runner, `maker/web/editor/dev/run.js`, serves the editor with `src/` live and runs scripts in headless
Chromium (its header says how; `dev/audit.js` screenshots every menu and dialog in both modes, light and dark).
Screenshots are kept outside the repository.

**Known flakes, each passing alone:** `tests/play.js` once waited past 120 s for the game's start in a full run;
`maker/test.sh`'s items route once missed a chuchu strike by a frame at the vault door. Its lantern route twice stopped
short walking round the Warden's blue warp (Dec 22: 28 units, and 50 at the arena's wall, where the fight had ended by
it and the way round went into it: `maker_boss_round`), the same ROM passing on the next runs. On a slower cloud container (Dec 21),
`test_format`'s `test_samples_are_fine_and_quick` checks `lantern.json` in 607 to 636 ms against its 600 ms budget, even
alone; the owner chose to leave the budget as it is. A flake in the play test is replayed frame for frame with
`scripts/playtest.sh --route R --seed N --rom ROM --out DIR`, run in the scratch runtime (`/tmp/maker-runtime`) with
`MAKER_PROJECT`, `MAKER_RUNTIME` and `MAKER_KIT` set as `maker/test.sh` sets them.

## Putting out the site

1. `python3 maker/web/make-site.py --out maker/out --dist /tmp/madmoon-site` (after a runtime build: the site carries
   `runtime.bps` and `runtime.json`, never the ROM).
2. Put it at the repository's root, leaving the source and the hand-written files alone:
   `rsync -a --delete --exclude /.git --exclude /source --exclude /README.md --exclude /CLAUDE.md --exclude /.nojekyll
   --exclude /MadMoonMaker.exe /tmp/madmoon-site/ ./` (from the repository's root), then commit. The site changes once
   that's on `main`. `MadMoonMaker.exe` there opens the site beside it for whoever downloads the repository: it's built
   again (`python3 source/maker/web/windows/make-exe.py --out MadMoonMaker.exe`) only when its own code changes.
3. Pages deploys in a minute or two. Where `stormef4.github.io` can't be reached (a cloud container), check with
   `gh api repos/StormEf4/MadMoonMaker/deployments` and its `statuses`.

The app to give out is that site in one file: `python3 maker/web/windows/make-exe.py --site /tmp/madmoon-site --out
MadMoonMaker.exe` (maker/README.md, "The Windows app").

A version bump is `maker/web/version.json`, the release notes `maker/site/RELEASE.md`.

## Where everything is written down

- `maker/README.md`: the runtime and makerkit, the format, the pool, checks and the meter, test-play, the smoke test.
- `maker/FINISH.md`: phases 5 and 6 (test-play, the sample, the site), and the names the maker uses.
- `maker/web/editor/README.md`: every file of the editor and how to add a part; `DESIGN.md`: the editor's contract;
  `EASY.md`: simple mode (its rules, screen, words and CSS prefixes).
- `maker/site/`: the site's front page, the 19-page manual, the licenses page, `RELEASE.md`.
- `maker/schema/`: the project format. `maker/projects/`: the samples (`lantern.json`, The Lantern Keep, is the
  finished one players meet first).
- `docs/`: the kit (adding things, the boss kit, how it works, CI).

## The owner's decisions

Each is standing until he says otherwise.

- **New mods on plain Majora's Mask** (Dec 18): the maker makes new dungeons on the plain game.
- **N64 now, a PC export later** (Dec 18): the maker builds on the N64 ROM; a later phase 7 exports the same project
  file for 2 Ship 2 Harkinian (its code mods were proved to work for it). Keep the project file and the editor free of
  anything only the N64 has.
- **Easy like Mario Maker, in its own look** (Dec 19): simple mode is the default and advanced mode keeps every
  setting. No Nintendo or Mario Maker art, sounds, names or screens; no likeness of the game's people, its Moon's face
  or Majora's Mask (symbols instead).
- **The editor wears the games' own menus** (Dec 23): every window, button, letter, icon, cursor and menu sound of the
  3D maker's screen is the game's own, read live from the maker's own ROM, as the 2D maker does. Majora's Mask's by
  default, Ocarina of Time's or our own by choice; ours until a ROM is chosen. Still nothing of a game in the repository,
  the site or the zip. (web/editor/README.md, "The game's look")
- **The first release is a public website** (Dec 20), named **MadMoonMaker**.
- **Remove limits** (Dec 20): every cap the maker set itself was raised (items 30, things remembered 119, start points
  32 a dungeon, game-room places 64); what stays is the game's or its save's (4 dungeons, 32 rooms and 48 doors each).
- **A Zelda look for the whole app** (Dec 22; it replaces the Moonlit night look of Dec 20): "make the whole app designed
  to be more zelda themed". The look is "The temple and the map": a carved green stone frame edged in gold, old map
  vellum (mossy slate in dark), slots with a gold cursor, storybook titles in Almendra, all our own drawing. Its tokens
  are `maker/web/editor/src/ui/theme.css`, its ornaments `ornament.css` beside it.
- **The game's own art as icons, from the maker's ROM only** (Dec 22): every tool and part shows the real model it
  stands for (a pot for pots), drawn live from the maker's own ROM on their own screen, and our drawing until there's a
  ROM. Nothing of the game's is in the repository, the site or the zip.
- **Both games** (Dec 22): "make the maker pull information from both OOT and MM": Ocarina of Time's models and more,
  read from the maker's own Ocarina ROM, beside Majora's Mask's.
- **The Zelda games' temples as templates** (Dec 22), playable and editable, within the kit's rules.
- **Everything in time, dungeons and cutscenes first** (Dec 21): MadMoonMaker will cover everything a Zelda maker
  can, not only dungeons; it starts with dungeons and a cutscene creator (a simple, powerful timeline, like Adobe's
  programs, for makers with no experience).
- **Every model of the game's, highly configurable, as simple as the rest** (Dec 22): a maker can place anything Majora's
  Mask has, each with its own settings, and simple mode stays pictures and plain words. The maker's own drawings keep
  to the rule above (no likeness); the real models are read from the maker's own ROM, on their own screen only.
- **The temples as templates** (Dec 22): the templates offer the temples of the Zelda games, whole, built again fully by
  the kit's own rules as if made in the maker, to play with in the editor. They're made from the maker's own ROM: no
  dungeon of the game's is ever in the repository or the site. Majora's Mask's four and Ocarina of Time's nine are in.
- Agents: at most about four at once, and as fast and lean as possible.
- **The kit built out for Ocarina of Time** (Dec 22): "Build the kit out as much as possible for OOT and add all assets
  models and animations to the editor". Bosses and creatures take any model of either game as a body, with attacks from
  one book of cards (README.md, "Bodies and attack cards"); Ocarina's own come ready-made, and its dungeons' templates
  use them. Its floors and walls, its music and its item pictures can be chosen wherever the maker's or Majora's can,
  its items' ways are uses any item can have (README.md, "Items"), and its dungeons look and sound like themselves: all
  of it filled in from each player's own ROM, with a stand-in for whoever hasn't one.
- **The maker matches the game, with more of its own** (Dec 23): "refine the 3d maker as much as possible making all
  assets, textures, and animations match the game plus more custom ones". The 3D view draws what the game draws
  (checked side by side with the running game: materials, light, poses, animations); both games' own walls and floors can
  be chosen, and the temples have theirs; and the maker's own things grow: textures (texkit's), set pieces
  (`makerkit/setpieces.py`) and moves for people (README.md, "People").
- **One repository a maker** (Dec 26): this one holds the maker of Ocarina of Time and Majora's Mask, its source and its
  site together; the owner's other makers have their own, and no code of one goes into another's.
- **Every dungeon of the vanilla games** (Dec 26): all of them are in the maker, and anyone can open and edit them as if
  they had been made in it in the first place.
- **The ROMs every time it opens** (Dec 26): the maker always asks to import the ROMs when it opens, and always uses the
  ROMs' own assets and everything else of theirs; the maker's own art is for people who press Skip.
- **Everything of the ROMs can be placed** (Dec 26), logic and assets, where it's possible, and each game plays
  identically to the original.
- **Playing it in the app, with the emulator's controls** (Dec 26): a keyboard layout that makes sense for the N64 by
  default, every key changeable, or a controller's own buttons; the owner's emulator is Rosalie's Mupen GUI, whose
  settings can be read in.
- **An app that opens with one click** (Dec 26): what people download has an .exe that opens the maker, with nothing to
  install or run first (maker/README.md, "The Windows app").
- **A ROM to play anywhere** (Dec 26): a project can be saved as a ROM that runs in the emulators people use.
- **The road** (Dec 26): first a dungeon maker, then a cutscene editor (done here), then tools to make whole Zelda games
  from the user's own ROMs, with models, animations, textures, bosses, mini-bosses, people, quests and side quests of
  their own.

## Lessons that cost time

- A bubble opens beside its room (`Plan.clearOf` keeps it off the 3D view) and hides while a part is held; the plan
  refits when a drawer opens.
- A field kept on blur holds a draft (`null` = the stored value), never an effect copying the stored value in (that
  wiped a name typed in the box's first frame), and reads `e.currentTarget.value`.
- In Pyodide, JavaScript's `null` arrives as `jsnull`: pass `undefined` or JSON.
- The play test reads objects only when the room is loaded (`roomCtx.status == 0`); a heart container counts as taken
  only once it has landed.
- A boss door's objects head both rooms' object lists (`scenekit`'s `WAY_OBJECTS`), or the door is invisible from one
  side.
- A room with nothing that needs an object has no object list command, so the game keeps the last room's objects
  there: the meter counts them (`"kept"`). The manifest writes every value as a u32: a negative define (a cutscene's
  Link, -1) reads back as 4294967295 unless the reader signs it.
- `modSave` is full (2 bytes left): anything new the runtime saves needs a `MOD_SAVE_VERSION` migration and a plan.
- The game walks Link in by himself, through any wall and out of the room, and puts him back where he came in, standing: a
  picture or a longer wait there was all that said so. Now the kit has him stand before a wall, and the smoke test says it
  when he falls out (maker/README.md, "Rooms on a grid").
- The play and smoke tests see numbers, not pictures: what's drawn wrong (an effect in a black square, a face without its
  eyes) only shows in a run with the frames on, looked at.
- The machine has 4 cores: run the emulator tests alone, and the editor suite with nothing else heavy.

## What's left

- A real person making a dungeon (the most useful next test), and real browsers, gamepads, touch and phones.
- Publishing the 0.1.0 release (the form above), MadMoonMaker's own license, and a bug-report link on the site.
- Lantern Keep's check takes about 1.3 s in Pyodide; only 8 item icons show at once; the place module's 16-step undo
  isn't checked by makerkit; the Lantern Keep's rod still lies on the floor.
- Open questions for the owner: a gallery of players' dungeons; the PC export (phase 7).
