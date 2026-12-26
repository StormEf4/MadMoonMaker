# Phases 5 and 6: test-play and the first release (MadMoonMaker 0.1.0)

The owner, 2026-12-20: "finish all inital phases", that is phase 5 (test-play: the emulator in the app, "start here",
the smoke test) and phase 6 (a sample dungeon, a short tutorial, a maker's manual, a release) of the plan ("The Zelda
maker: a rough plan"). His calls the same day: the release is **a public website** (GitHub Pages, from a repository of
its own that holds only the built site), and the maker is named **MadMoonMaker**. (Since Dec 26, 2026, the source is in
that repository too, in `source/`: HANDOFF.md, "This repository".)

This file is the contract the four parts below are built on, as `web/editor/DESIGN.md` was for phase 4. Each part keeps
to it; a change to it is the lead's.

## What's already proved

- The browser emulator: EmulatorJS 4.2.3 with its mupen64plus_next core (npm `@emulatorjs/emulatorjs@4.2.3`,
  `@emulatorjs/core-mupen64plus_next@4.2.3`, the core's `mupen64plus_next-wasm.data`, a 7z of
  `mupen64plus_next_libretro.{js,wasm}`) boots a maker ROM (the core sample's) in headless Chromium with SwiftShader
  (`--use-angle=swiftshader --enable-unsafe-swiftshader`): the title demo plays, about 35 core frames a second there
  (a real machine's GPU is far faster). Its only fetch outside its folder is a version check on
  cdn.emulatorjs.org (`checkForUpdates`), which we take out. No RAM call is exported; `EJS_emulator.Module.HEAPU8` is
  the core's memory, and RDRAM is found in it (below).
- The kit's lifecycle dispatcher has `onSceneEnter` (Play_Init, before the scene's file is read) and
  `ModScene_EnterInstead(entrance)` (`z_mod_foreign.c` uses it): a module row can send the very first scene, the
  title demo's, somewhere else.
- The pool's header has `start` (the project's own way in, kept for the app) and a spare `u32 pad2` at 0x08C.

## The names

- The app is **MadMoonMaker** wherever a maker or a player reads it (titles, the welcome, the site, the manual). The
  code and the kit's docs keep "the Zelda maker"/"maker" for their own names (folders, modules, makerkit).
- Version **0.1.0**, in one place: `maker/web/version.json` (`{"name": "MadMoonMaker", "version": "0.1.0"}`), read by
  the editor (its About/Help footer) and the site.
- What a player puts on their own copy, the `.bps`, is **your game file** ("Save a file to share"); the whole game built,
  the `.z64`, is **a ROM** ("Save as a ROM"), its maker's or player's alone; the player's own is **your copy of the
  game**.
- Never a Nintendo name, logo, picture or sound of the games on the site or in the app's own art; the game is named
  only as what the player must own ("your own copy of Majora's Mask, the US version for the N64").

## Part 1, start: start here, the live block, the smoke test (runtime, makerkit, play test)

**Start here.** The pool header's `pad2` becomes the test start:

    /* 0x08C */ u16 testStart; // A test build's start (an entrance): the game boots straight in (0: none)
    /* 0x08E */ u8 testFlags;  // MOD_MAKER_TEST_* (none yet: 0)
    /* 0x08F */ u8 pad2;

With `testStart` set, the runtime (a row of the maker's module at `onSceneEnter`) sends the first scene entered after
power-on or a reset (the title demo's) to `testStart` instead, with a new file made in RAM as the game makes one (never
written to the flash): human Link, the Kokiri Sword and the Hero's Shield on B and as gear, three hearts, the first
day's morning, the clock running, `gameMode` normal. A test build is never shared: makerkit writes `testStart` only
when asked, and the shared build's header keeps 0 there (its bytes as before).

makerkit: `api.build(plain_rom, runtime_bps, project, manifest, test=None)`. `test` is `None` (the shared build), or
`{"scene": name or index, "room": name or index}` (Link in that room: at the room's first spawn, else at a new spawn
added for the test build on the room's floor, the free cell nearest its middle, facing its first door), or
`{"start": true}` (the project's own start; its first scene's first spawn when it has none). The answer gains
`"test": {"scene", "room", "spawn", "entrance"}` (what Link starts at). The CLI: `python3 -m makerkit build ...
--test SCENE[/ROOM]` and `--test start`. The worker's `build` op passes `test` through (`kit.build(project,
{test})`).

**The live block.** `gModMaker` gains, at its end, what the runtime writes every frame of Play (from a `frameWorld`
or `post` row; through a time stop too):

    typedef struct ModMakerLive {
        /* 0x00 */ u32 magic;    // MOD_MAKER_LIVE_MAGIC 0x4D4B4C56 "MKLV"
        /* 0x04 */ u32 frames;   // Play frames since power-on (it stops: the game stopped)
        /* 0x08 */ s16 sceneId;  // play->sceneId
        /* 0x0A */ s8 room;      // play->roomCtx.curRoom.num
        /* 0x0B */ u8 booted;    // 1 once a test build has booted into its start
        /* 0x0C */ u16 entrance; // gSaveContext.save.entrance
        /* 0x0E */ u8 makerScene; // 0 to 3: the project's scene (SCENE_MOD_MAKER_n), 0xFF: a scene of the game's
        /* 0x0F */ u8 health;    // gSaveContext.save.saveInfo.playerData.health / 16 (whole hearts)
        /* 0x10 */ Vec3s pos;    // Link's position
        /* 0x16 */ u8 pad[2];
    } ModMakerLive; // size = 0x18

`runtime.json`'s `values` gain `"&gModMaker.live"` (its address in RDRAM, 0x80xxxxxx) and
`"MOD_MAKER_LIVE_MAGIC"`, and `"sizeof(ModMakerLive)"`, so a reader needs nothing else. Readers: the editor's play view
(part 2) and the smoke test.

**The smoke test.** `maker/smoke.sh [PROJECT.json ...]` (all of maker/projects/ when none is named), on the kit's
play-test harness (desktop mupen64plus, as `maker/test.sh`): for every room of every scene, Link put there (a start-here
build, or one build and the game's own scene changes between them: the part's choice, timed), then a short wait with
the game running: it checks the room arrived (the live block), the frames go on (no crash, no hang), Link stands on a
floor, and the actors' heap keeps the kit's margin (the play test's memory numbers). It prints one line a room, in
words, and fails on any. Budget: every sample in about five minutes. Its route parts live with the runtime's
(`maker/runtime/tools/playtest/route_parts/`). A play-test route `maker_start` proves start here: a test build of the
core sample into its second room has Link there with no button pressed, the title never shown; and the shared build
still boots to the title (maker_core as before).

Owns: `maker/runtime/` (C, parts, manifest), `maker/makerkit/` (api, pool, project, rooms/scene for the spawn, the
CLI, tests), `maker/smoke.sh`, `maker/test.sh`'s route list, maker/README.md's "Test-play: start here" and "The smoke
test". Doesn't touch `maker/web/`.

## Part 2, play: the emulator in the editor, and the player's page

**The emulator, vendored.** `maker/web/emulator.py` (stdlib): fetches the two npm tarballs above from
registry.npmjs.org at their pinned versions, checks each against its pinned sha512 (the registry's `dist.integrity`),
keeps them in a cache (`maker/web/.cache/`, git-ignored), and writes `dist/emulator/`: EmulatorJS's `data/` (the
loader, `src/`, `emulator.css`, `compression/`, `localization/en-US.json`), the core's `mupen64plus_next-wasm.data` and
`-legacy-wasm.data` and its report, its two licenses (EmulatorJS GPL-3.0, the core GPL-2.0) and `SOURCES.md` (the
versions and their source repositories); with our one change, written down there: no update check. Nothing of it is
committed. `make-page.py` calls it (one line), so every page build has it.

**The host page.** `maker/web/emulator/play.html` (+ `host.js`), copied to `dist/emulator/`: EmulatorJS for one ROM,
given by `postMessage`. The contract (parent and host page on the same origin):

- parent to host: `{type: "rom", bytes: ArrayBuffer, name, live: {address, magic, size} | null}`, `{type: "pause"}`,
  `{type: "resume"}`, `{type: "reset"}`, `{type: "stop"}`;
- host to parent: `{type: "ready"}` (send the ROM), `{type: "started"}`, `{type: "live", ...}` (the live block's fields,
  about twice a second, once RDRAM is found: the boot code's first words, ROM 0x1000 onward, are at the ROM's entry
  point in RDRAM, as 32-bit words in the core's own byte order; the live block is read at its address from there, and
  only while its magic is there), `{type: "stopped", reason}` (the frames stopped for 3 s, or the core failed).

**In the editor.** A **Play** button beside Build (simple mode's top bar, and advanced mode's): "Play this room" (the
room on screen) and "Play from the start" (the project's start). It checks first (errors: no play, the hint says why),
builds a test build in the worker (`test`: the room, or `{"start": true}`), and opens the play view over the editor:
the game large, keys and pad in a card beside it (the controls EmulatorJS gives, in words), what the live block says
("In Room 2", "The game stopped" with Back), Restart here, Back to editing (the game stops; nothing of it is kept).
Build's dialog loses "comes in a later update" and gains Play. Class prefix `pv-`.

**The player's page.** `maker/web/play/` (written to `dist/play/`): for someone given a dungeon: their own ROM (checked
as the editor checks it: the US 1.0 game), the dungeon's `.bps` (picked or dropped), then **Play here** (the host page)
or **Save as a ROM** (`.z64`, for their own emulator or a cartridge). The BPS is applied in JavaScript (its
checksums checked: the source's, the target's, the patch's), so the page needs no Python. Class prefix `pp-`.

**Tests.** `tests/play.js` (run by test-editor.js): Play on the core sample's second room in simple mode, the emulator
running in the play view, the live block reading that room of the project's scene with no button pressed (part 1's
start here), Back to editing; no page errors. `maker/web/test-play-page.js`: the player's page applies the core
sample's patch to the ROM and the result is the command line's ROM byte for byte; Play here boots. Headless Chromium
needs WebGL2: test-editor.js and the new tests launch it with `--use-angle=swiftshader --enable-unsafe-swiftshader`.

Owns: `maker/web/emulator.py`, `maker/web/emulator/`, `maker/web/play/`, `maker/web/editor/src/play/`, the Play
button's lines in `src/easy/topbar.js`, `src/easy/build.js` and advanced mode's top bar, `src/kit.js` and
`src/kit/worker.js` (the `test` argument), `tests/play.js`, `maker/web/test-play-page.js`, test-editor.js's launch
flags, the editor README's "Test-play" section. Until part 1 is merged, makerkit's `build` has no `test`: the part may
add `test=None` to `api.build`'s signature (accepted and ignored) and nothing else of makerkit; the merge takes
part 1's.

## Part 3, sample: a finished dungeon

A real little dungeon made only of what simple mode offers, in `maker/projects/` (its file name the part's choice),
fun to play for ten to fifteen minutes: a way in from Termina (a door of the game's world, as the samples have), a
person at the entrance who says what's going on, six to nine rooms on the grid with heights, a small-key chain (a key in
a chest, a locked door), switches and a push block or torches, a room cleared of enemies that opens something, an
item of the project's found in a chest and needed further on, a boss with two phases and its title card, a reward and
the way out. It checks clean, its meter stays green, and a play-test route plays it from Termina's door to the boss's
defeat and back out (the harness's helpers as the other routes use them). It's the welcome's first example ("A
finished dungeon to play"), and its patch is what the site's player's page offers to try.

Owns: its project file, its route part, `maker/test.sh`'s list if it needs a line, the welcome's order and its picture
(`src/easy/welcome.js`), maker/README.md's line on the samples.

## Part 4, site: the manual, the tutorial, the site, the release

**The site's tree** (`maker/web/make-site.py --out maker/out --dist DIR`: runs make-page.py, then adds its own):

    index.html        the front page (part 4): what MadMoonMaker is, Open the maker, Play a dungeon, the manual
    build.html        the phase-3 build page (make-page.py writes it here now, not as index.html)
    editor/           the editor (make-page.py)
    play/             the player's page (part 2)
    emulator/         the emulator (part 2)
    manual/           the maker's manual (part 4)
    licenses/         every part's license and source (part 4)
    samples/, makerkit.zip, runtime.bps, runtime.json   (make-page.py)
    .nojekyll, 404.html

Relative paths only, so it works at `https://<user>.github.io/MadMoonMaker/` and from a folder.

**The manual.** `maker/site/manual/*.md` (written for makers who never coded), turned into pages in the site's look by
make-site.py (a small Markdown reader of its own, stdlib): what it is and what you need; **Your first dungeon** (the
short tutorial: the tour's seven steps, with what each does, then Play); each part of the maker (rooms and the ground,
things, enemies, puzzles and connections, doors and the map, people and talk, the boss, items, words); testing (Play,
a copy to play elsewhere); sharing (the `.bps`, the player's page, what never to share: the game itself); limits (four
scenes, 32 rooms, the meter); when something goes wrong; credits. No pictures of the game; the maker's own drawings
(its art registry's SVGs) where a picture helps. The editor's Help links to it.

**The front page and the licenses.** The front page in the app's own look (theme.css), drawn, no screenshots of the
game. The licenses page lists every third-party part with its license and source (Pyodide MPL-2.0, Preact MIT, htm
Apache-2.0, three.js MIT, EmulatorJS GPL-3.0, mupen64plus-next GPL-2.0), and says MadMoonMaker is a fan-made tool,
not Nintendo's, and needs the player's own copy of the game.

**The release.** `maker/site/RELEASE.md` (0.1.0's notes, for the GitHub release form) and the site built by
make-site.py, checked by `maker/web/test-site.js` (every page loads with no error, every link inside the site resolves,
the editor opens from the front page, the manual's pages link to each other). The lead puts the built site in the site's
repository and asks the owner to make it public and turn Pages on.

Owns: `maker/site/`, `maker/web/make-site.py`, make-page.py's `build.html` (and test-page.js's), `maker/web/version.json`,
the name in the editor's own words (the page title, the welcome, Help's footer and its link to the manual),
`maker/web/test-site.js`, `.gitignore`'s lines for the site's output.

## Every part keeps to these

- Its own copy of the repository and its own branch; it commits there and never pushes; the lead merges.
- The kit's CLAUDE.md and maker/README.md's rules: nothing from a ROM is committed (no ROM bytes, no frames of the
  game, no screenshots with the game in them: those stay in /tmp); only patches are ever shared.
- The editor's DESIGN.md and EASY.md rules (views, store, words, class prefixes; a field kept on blur holds a draft).
- Its tests pass in its copy before it reports: test-editor.js (with every part's tests), makerkit's tests, and, for
  parts 1 and 3, maker/test.sh on the samples (alone: the machine has four cores, and the play test's timing slips
  under load).
