# The Zelda maker: its runtime and makerkit

The Zelda maker lets someone who doesn't write code make a new mod of Majora's Mask: lay out rooms, put things in them,
write what people say, and get a patch. Its plan is the doc "The Zelda maker: a rough plan". This folder is the part
under the app:

- **the runtime** (`runtime/`): the kit with the maker's general pieces put in, built once with the decomp's toolchain
  into a ROM (`runtime.z64`) and its manifest (`runtime.json`). Its actors, scenes and text read everything they are
  from a **pool** of data at the end of the ROM;
- **makerkit** (`makerkit/`): writes a project (a JSON file) into a copy of the runtime's ROM, as the pool and its
  scene and room files, and makes the one patch a player applies, from their own ROM to it (the build page, `web/`,
  runs it in the browser). Pure Python, the standard library only, so the app runs the same code in a browser
  (Pyodide). A project takes a fraction of a second and no compiler;
- **sample projects** (`projects/`), each played by the play test on a route of its own; the first a maker meets is
  `projects/lantern.json`, The Lantern Keep, a finished little dungeon to play from start to end ("The Lantern Keep").

The runtime is a build of the kit, never part of it: like the trial build (docs/adding-things.md, "Trying a scene in a
real build"), it's put into a throwaway copy of this checkout. The kit's root stays the blank kit.

## Building the runtime

In an installed checkout (`scripts/install.sh YOUR_ROM.z64`):

    maker/build-runtime.sh [--check] [--out DIR] [--scratch DIR]

It copies the checkout to the scratch folder (`/tmp/maker-runtime` by default), puts the runtime in
(`runtime/apply.py`), builds it, and writes to `maker/out/`:

- `runtime.z64`: the runtime's ROM, made from your ROM. Never share it or commit it;
- `runtime.bps`: the patch from your ROM to it, what's shared;
- `runtime.json`: its manifest: the runtime's id, its numbers (table ids, scene ids, flag kinds, the sizes of its
  records), and the game's actors, objects, scenes, entrances and songs by name, which makerkit reads; and
  `scene_names`, every name and macro a scene's C can use (`tools/scenekit.py`'s `scene_names`), which the scenes'
  binary backend takes; and `game_scenes`, where each of the game's own scenes and its rooms are in the plain ROM
  ("The game's rooms" below). Each of its numbers is checked against IDO's as the manifest is written, and the runtime's
  four halls, written by the backend with them, against the built ROM's own files;
- `runtime-id.txt`: which build it is.

`--check` also runs `scripts/check.sh` in the copy: every rule of the kit holds inside the runtime too.

`apply.py` runs each part of the runtime (`runtime/parts/<part>.py`, in its `PARTS` order) in the copy: first the
kit's own commands (`new-actor`, `new-scene`, `new-module`...: every list a new thing needs gets its line), then the
runtime's sources (`runtime/src/`, `spec/`, `tools/`) copied over what those commands started, then each part's few
edits of its own. The runtime's id is a hash of the copy's sources: a project is written for exactly one build of it,
and a project of another build is left out whole, as if there were none. Among the core's edits are the file table's
rows for a project's scene and room files (`MOD_MAKER_FILE_ROWS` of them, the vanilla `src/dmadata/dmadata.c`'s
padding after the table's end made that much longer: "The pool" below).

## Writing a project into it

    cd maker
    python3 -m makerkit check projects/core.json --runtime out/runtime.json
    python3 -m makerkit build YOUR_ROM.z64 projects/core.json --runtime out/runtime.json -o out/core.bps
    python3 -m makerkit fill out/runtime.z64 projects/core.json -o out/core.z64 --bps out/core-runtime.bps

`check` writes the project in memory and reports every problem it has, as the app does on every change (with `--json`,
`{"ok": ..., "diagnostics": [...], "measures": {...}}` for the app, exiting 1 when there's an error; "Checks and the
meter" below). `build` makes the one patch a player applies: from their own ROM straight to the project's, made from
`runtime.bps` (beside `runtime.json`, or `--runtime-bps`) and the project; `--rom` writes the project's ROM too, for an
emulator. `fill` writes the project into a copy of the runtime's ROM and makes the patch from the runtime to it (what
`maker/test.sh` plays), and refuses a project with an error. `info` says which runtime a ROM is. `build` and `fill` with
`--test SCENE[/ROOM]` or `--test start` make a test build, for your own play only ("Test-play: start here" below);
`smoke` writes the smoke test's builds ("The smoke test").

A player applies the one patch to their own ROM (Majora's Mask US 1.0): with the player's page (`web/play/`, below),
the build page (`web/`), Floating IPS or any BPS patcher.

### The app's calls

`makerkit/api.py`: plain bytes and dicts in and out, the same in CPython and in the browser, with no file read.

- `check(project, manifest, oot=None)`: the project checked as the app does on every change, `makerkit.check`'s (written in
  memory, nothing compressed: "Checks and the meter" below): `{"ok", "error", "warnings", "diagnostics", "measures",
  ...}`, every problem with its JSON Pointer and its place in words (`"place"`), errors first, each level in the
  project's order, and the meter's readings; once the project is written whole, its counts too (`"pool"`, `"files"`,
  `"files_size"`, `"messages"`, `"records"`). `"ok"`, `"error"` (the first error's words) and `"warnings"` (their words)
  are there for a simple use.
- `build(plain_rom, runtime_bps, project, manifest, test=None, oot=None)`: `{"ok", "error", "warnings", "rom", "patch",
  "sizes", "times", "test"}`. It checks the plain ROM by its SHA-1 (`d6133ace...`, Majora's Mask US 1.0 as dumped)
  after putting it in .z64 byte order from .v64 or .n64 (as the kit's patcher does, `tools/fillkit.py`'s `to_z64` and
  `identify`), applies `runtime.bps` (the runtime's ROM is kept for the next build of the same ROM and patch), writes the project in
  (`fill`), and composes the one patch. A project with an error isn't built: its `"error"` is the first error's, and
  its `"diagnostics"` every problem the check found, each with its place. With a `test` it's a test build ("Test-play:
  start here" below), and `"test"` says where Link starts: `{"scene", "room", "spawn", "entrance", "added"}`; without,
  the shared build, `"test"` is `None`. `oot` (`check`'s too) is the maker's ROM of Ocarina of Time in .z64 order, for a
  project with its models; `"needs"` is then `["oot"]` ("Ocarina of Time's models" below).
- `place(project, path)`: where a diagnostic is, in words, from its JSON Pointer and the project: a scene, a room or a
  thing of a list by its name where it has one, otherwise by its place in the list ("scene keep, room vault, its 3rd
  thing, its pos", "text hall_title", "the project's items"); the pointer itself where it names nothing the project
  has.

**One patch from the plain ROM.** The project's ROM differs from the runtime's only in the header's checksum, the
pool's row, the rows of the project's files, and the pool and the files past the runtime's last file (and the ROM's
growth past its end). So the one patch is `runtime.bps`'s own actions, their bytes copied as they are, outside those
ranges, and the ranges' bytes written in (`rom.bps_compose`): one read of `runtime.bps`, never a comparison of two
ROMs byte by byte. A copy of the runtime's patch from a byte the project changes (its target-copy action) is written
out as the bytes instead. Its size is `runtime.bps`'s and the project's.

### The build page

`web/`: the page a player (or the app) makes the patch with, everything in the page and nothing uploaded. Its folder is
made by `web/make-page.py --out DIR [--dist DIR]` (`web/dist/` by default, git-ignored): the page (`build.html`, from
`web/build.html`), makerkit as one file (`makerkit.zip`) with the kit's modules it imports, `runtime.bps` and
`runtime.json` from the runtime's out folder, the sample projects and `version.json` (the app's name and version,
`web/version.json`, read by the editor and the site); nothing from the ROM. The kit's modules are read from the imports
(`make-page.py`'s `kit_modules`: each `tools/` module one of makerkit's imports, and each one those import, an import
inside a function too), never listed by hand: `rooms.py`'s `modelkit`, `scenekit` and `texkit`, `scenekit.scene_files`'s
`binkit`, and what they import, at the zip's top, where makerkit finds them first (375 KB in all). So rooms on a grid,
the kit's checks of them and the scenes' binary backend run in the page as on the command line, with the same bytes.
Serve the folder (any static server). The player chooses their ROM (checked by its SHA-1 in the page), Ocarina of Time's
if the project has models of it, and a project (or a sample), sees its check, and saves the patch, and the ROM for an emulator. The check lists each error and warning
where it is (its place in words, `api.place`; errors first), and the meter: its warnings and a line for each room, its
heap (and with the room through its worst door) and its object space each a share of what the game has. Python is
Pyodide, from cdn.jsdelivr.net (its version and its script's hash in the page), or a local copy: `?pyodide=/path/` (a
path on the page's own server).

### The editor

`web/editor/`: the app itself, where a maker who doesn't code makes a whole project: the project's tree, a form for
every part of it built from the format (`maker/schema/`), undo and redo, the check after every change with each problem
where it is and the meter, the games' ROMs asked for each time it opens (web/editor/README.md, "The opening"), Build,
Open, Save and an autosave. It runs makerkit in Pyodide in a worker, and the parts' views (a room drawn on its grid
beside its 3D view, the scene's map with its ways and keys, the game's rooms, each room thing's inspector, people and
talks, and more) are registered on its shell. `make-page.py` writes it beside the build page, in `dist/editor/`. How to
make it, serve it, test it and add to it: [web/editor/README.md](web/editor/README.md); its design and the contract its
parts share: [web/editor/DESIGN.md](web/editor/DESIGN.md). Its Play plays the project in the browser's own N64 emulator
(web/editor/README.md, "Test-play").

### The player's page

`web/play/`, written to `dist/play/` by `make-page.py`: the page for someone given a dungeon, with no Python. They
choose their own ROM (checked as the editor checks it, in the page: put in .z64 order from .v64 or .n64, its SHA-1
Majora's Mask US 1.0's; a decompressed copy, a ROM that has a dungeon in it already or another game each told apart,
`rom.js`'s `plainRom`) and the dungeon's `.bps` (picked or dropped on the page), and the patch is applied in JavaScript
(`rom.js`'s `applyBps`), its three checksums checked (the patch's own, the source's and the target's, each a CRC32) and
every action kept inside its game. A dungeon with models of Ocarina of Time's gets one more step, that game: `fill.js`
reads the kit's fill table in the patched game and fills its holes from the player's own ROM (checked the same way,
kept the same way, `oot` in the store), each piece's sha1 checked, byte for byte what `makerkit.filled` makes; "go on
without it" leaves the crystals. Then **Play here** (the game in the emulator's host page, `dist/emulator/play.html`,
the same as the editor's Play: web/editor/README.md, "Test-play") or **Save as a ROM** (`<dungeon>.z64`, for their own
emulator or a flash cartridge; the page says to share the `.bps`, never the game). The ROM is kept in the browser for
next time, in the editor's own store (so a ROM chosen in either page is there in the other). The editor's look and its
light and dark themes (`../editor/src/ui/theme.css`), and its controls: the keys card, and the panel that changes them
(`src/play/controls.js` and `pad.js`, what's set kept for both pages: web/editor/README.md, "The controls"); classes
`pp-`. Nothing is uploaded. Opened as `play/?try=TOKEN`, by the editor's **Try it as a friend would**
(web/editor/README.md, "Simple mode: the frame"), it takes the game file just built from the same store (`try`, matched
by its token, then deleted) and says it came "from the maker": the page as a friend has it once they've chosen the
file.

The emulator itself, `dist/emulator/`, is written by `web/emulator.py` (run by `make-page.py`): EmulatorJS and its N64
core at pinned versions, fetched from the npm registry once into `web/.cache/` and checked against their pinned
sha512s, never committed (web/editor/README.md, "Test-play").

## How its game begins

The game file a project becomes (Save as a ROM in the editor, `api.build`, `makerkit fill`) is a whole game, played from
its title screen and file select like the game itself. The project's `"begin"` says where a new file of it starts
(`makerkit/project.py`'s `BEGINS`):

- `"dungeon"`: at the project's own start (`"start"`, else its first scene's first spawn), the game's opening never
  seen: human Link with the game's new file's things, Tatl with him, the first day at 8:00. It's what the editor gives a
  new project and `temple.py` a game's dungeon;
- `"town"`: in South Clock Town at the first day's dawn, past the opening (the first cycle over): the ocarina on
  C-left, the Song of Time and the Song of Healing, the Deku Mask and Tatl. The project is wherever its places have its
  door;
- `"game"`, or none: as the game's own does, with its opening. Every project from before this field stays as it was.

`"clock"` says how time goes in the project's scenes (`CLOCKS`): `"runs"`, as in the game (the same with none), or
`"still"`, no time passing there, as in a dungeon of Ocarina of Time's (`temple.py` gives that to each of that game's).
It's each room's own speed of time, written in the room's file, so the game's own scenes keep theirs.

**In the runtime** (`z_mod_maker.c`), from the header's `begin` and `start` ("The pool"). What Link has by then is given as
the file is made (`ModMaker_OnNewFile`, a row at `onNewFile`), so the file select shows it. A game that begins in the
project has the first scene of a file opened sent to the project's start (`ModMaker_BeginsHere`, from the row at
`onSceneEnter`, through `ModScene_EnterInstead`), and so has:

- a file opened again: it's at the project's start each time, with what it has;
- a new cycle: the Song of Time's, and the one after the moon has fallen (`onMoonCrashAfter`: the scene after the game's
  last cutscene of it, in place of the clock tower and the mask salesman);
- not an owl statue's save, which goes back to its statue as ever.

Its **progress is kept as Link goes on**, for a dungeon has no owl and nobody should have to know the Song of Time to turn
the game off: in the project's scenes, once something is done or found (the scene's flags, the inventory, the keys, the
songs, the mod's own state; not rupees, arrows, magic or health: `ModMaker_Progress`), and Link has been free for a
second, the file and its copy are written to the flash as the game writes them at a new cycle, while play goes on
(`ModMaker_KeepProgress`). A scene change waits for a write that's begun. A game that begins in town, or as the game's
own, is saved as the game's is.

**The way back out** (an exit `"back"`) leads to where Link came in by a door of the game's. In a game that begins in the
project he came in by none, so it's marked as the project's own door marks it (`ModMaker_MarkWayOut`): out of its first
door in Termina with a way back, or beside the clock tower's square in South Clock Town where the project has no door.

Any emulator of the N64 plays the file, and a flash cartridge: its header's checksums are made again (`rom.py`), it's in
.z64 order, and it keeps a file in the game's own flash (1 Mbit), also where an emulator doesn't know the ROM and works
the save's kind out by itself. An emulator that names its saves by the ROM's own hash (Rosalie's Mupen GUI) gives each
game made its own, so a dungeon saved again after a change starts with no files.

The play test's routes `maker_begin` and `maker_town` (`runtime/tools/playtest/route_parts/maker_begin.py`) prove it on the
core sample (`maker/test.sh` writes `out/core-begin.z64` and `out/core-town.z64`): a new file opens at the project's
start with no scene of the game's before it; a thing touched and a flag set in its second room are in the flash with no
save asked for; the console turned off and on, the file opens at the start with both; the moon falls and the new cycle
is at the start again; the way back out is the project's door in Termina; and a game that begins in town is in South
Clock Town at dawn with the ocarina. `tests/test_begin.py` has the header's bytes, the words that are neither, and the
still clock in every room.

## What Link begins with

A project's `"link"` is what Link has as its game begins (`makerkit/parts/link.py`, whose notes give every key): his
hearts (1 to 20), his magic and his double defense, his rupees and his wallet, his sword and his shield, the game's
things and masks and the project's own items by name (`"has"`), how much his quiver and his bomb bag hold, his bottles
and what's in them, the songs he knows, and what's on his C buttons (unasked, the first three things he has). Without
it he has what a new file of the game's has.

```json
"link": {"hearts": 8, "magic": 1, "sword": "razor", "shield": "mirror", "has": ["bow", "fire_arrow", "goron_mask"],
         "bottles": ["fairy", "empty"], "songs": ["sonata"], "buttons": ["fire_arrow", "goron_mask", null]}
```

It holds in a game that begins in the project or in Clock Town ("How its game begins"), and in every test build
("Test-play: start here"), so a room can be tried with what he's meant to have by then. A game that begins as the
game's own does gives him none of it: he comes with what he has found there.

**In the runtime** it's one record (`MOD_MAKER_TABLE_START`, `mod_maker.h`'s `ModMakerStartRec`): the save's own fields
as they'll be (the inventory's slots and their counts, the upgrades, the songs, the sword and shield, the buttons),
worked out by makerkit from the manifest's numbers and laid over a new file's own as it's made
(`ModMaker_BeginWith`, after what "How its game begins" gives), so the file select shows his hearts and what he has is
saved like anything he finds. The project's own items are given by the kit's item registry (`ModItem_Give`).

A part may ask what he can come to have (`link.gives`: from this, and from the project's chests, people and shops): a
fight of the game's that can't be won without fire arrows says so when nothing gives them ("The game's own fights").
What needs magic with none to begin with is a warning (`link-magic`): the game's own way to a meter, a Great Fairy, isn't
in a project. The games' dungeons each have what he has by then in the game's usual order (`makerkit/temple_links.py`).

In the editor it's a page of pictures, in simple mode and in advanced (`web/editor/README.md`, "What Link begins with").

`tests/test_link.py` reads the record back for each thing he can have, and what's refused, and where; that he begins
with it, and with no more, is the first step of the route `maker_fights` ("The game's own fights").

## Test-play: start here

A **test build** is the project written as ever, and its pool's header (`testStart`, "The pool") names where the game
starts: from power-on, or a reset, Link is straight there, with no title screen, no file select and no button pressed.
It's for the maker's own play (the editor's Play, part 2 of `FINISH.md`), never shared: makerkit writes `testStart`
only when asked, and the shared build keeps 0 there, its bytes as before.

    python3 -m makerkit fill out/runtime.z64 projects/core.json -o out/core-start.z64 --test hall/inner
    python3 -m makerkit build YOUR_ROM.z64 projects/core.json -o out/core-start.bps --test start

The test (`api.build`'s `test`, the command line's `--test`; `makerkit/testplay.py`):

- `{"scene": S, "room": R}` (`--test S/R`, each a name or its place in its list from 0; `--test S` the scene's first
  room): Link in that room, at the first of the scene's spawns in it. A room with none gets one for the test build
  only (`testplay.room_spawn`): on its free floor nearest its middle (flat and dry, off its pits and exit pads, clear of
  its things, its pieces and its doorways, and where it can be well off a boss), standing, facing its first door. A scene
  that has all its spawns (`MOD_MAKER_SPAWNS`, 32) and none in the room, or a room with no free floor, is an error at
  `/test`, as is a scene or a room the project hasn't;
- `{"start": true}` (`--test start`): the project's own start (`"start"`), else its first scene's first spawn.

The answer's `"test"` (and `ctx.test`) is `{"scene", "room", "spawn", "entrance", "added"}`: `"added"` the spawn added
for it, or `None`.

**In the runtime.** The maker's module has a row at `onSceneEnter` (`ModMaker_OnSceneEnter`, `z_mod_maker.c`): as the
first scene after power-on or a reset is entered (the title demo's, `gameMode` the title screen's), with `testStart`
set, it makes a new file in RAM as the game makes one and opens it (`ModMaker_TestFile`: `Sram_InitNewSave`, the
kit's rows for a new file, a file loaded and its save read, and what the file select sets as it opens a file), and
sends the scene to `testStart` instead (`ModScene_EnterInstead`). The file is the game's new one: human Link, the
Kokiri Sword on B and the Kokiri Sword and the Hero's Shield as his gear, three hearts, the first day at 8:00 with the
clock running, `gameMode` normal. It's no file's: `fileNum` 0xFF (as the game's own map select's), so the Song of
Time and an owl save write nothing, and the flash save off, so the pause menu's save writes nothing either: nothing of
a test build reaches the flash. The start is taken once (a reset clears the module's state with the code segment's,
and the next boot starts there again), and once more after the moon has fallen: the test starts again, with a new file
again. The way back out is the shared build's of a game that begins in the project ("How its game begins").

**The live block.** `gModMaker.live` (`ModMakerLive`, `mod_maker.h`) is written every frame of Play, by the maker's
rows at `post` (after Player's update, in a time stop too) and `drawHud` (while the game's paused too): its magic
`MOD_MAKER_LIVE_MAGIC` (`MKLV`), the Play frames since power-on (counted once a game frame: they stop when the game
does), the scene and room, whether a test build booted into its start, the entrance, the project's scene (0 to 3, or
0xFF in a scene of the game's), Link's health in whole hearts and his position. `runtime.json`'s `values` have its
address in RDRAM (`"&gModMaker.live"`, the built ELF's `gModMaker` and its offset), its magic, its size and each
field's offset (`"ModMakerLive.<field>"`), so a reader of the game's memory (the editor's emulator, the smoke test)
needs nothing else.

The play test's route `maker_start` (`runtime/tools/playtest/route_parts/maker_start.py`, in `maker/test.sh`) proves it:
the core sample's test build into its second room, played from power-on with nothing pressed, has Link at the spawn
added there with the title never shown and the file select never run, the file the game's new one (and `fileNum`
0xFF), the clock running, and the live block saying where he is, frame for frame.

### The site

MadMoonMaker's website, for GitHub Pages: `web/make-site.py [--out DIR] [--dist DIR]` (`web/dist-site/` by default,
git-ignored) runs `make-page.py` into its folder and writes around it the site's own pages from `site/`: the front
page (`index.html`), the maker's manual (`manual/`, a page for each `site/manual/*.md` in the order of
`site/manual/index.md`'s contents, by the builder's own small Markdown reader), the licenses of every part made by
others (`licenses/`, each version read from the repository), `404.html` and `.nojekyll`. Every link is relative, so
the folder works under `/MadMoonMaker/` and from any server; its pictures are the editor's own drawings (its art
registry), never the game's. A page of the manual is a `.md` file in `site/manual/` and a line in `index.md`'s list;
a link to a page or a heading that isn't there stops the build. The play part's `play/` and `emulator/` are linked
from the site and written by `make-page.py` once that part is in. The notes for the GitHub release are
`site/RELEASE.md`.

### The Windows app

`MadMoonMaker.exe` is the maker as one file that opens with a double-click: `web/windows/make-exe.py --site DIR --out
MadMoonMaker.exe` builds `web/windows/MadMoonMaker.cs` with the whole site (`make-site.py`'s folder) in it, on any
machine with a C# compiler (`apt-get install mono-mcs`; Windows has its own). It needs nothing installed: Windows 10 and
11 come with the .NET Framework it runs on, whose own list of what it has is what it's compiled against (fetched from
NuGet, pinned and checked, cached in `web/.cache/`), never the compiler's: Mono's libraries have more.

- It gives the site to this computer's own browser, at `http://localhost:8642` and nowhere else. A browser keeps the
  ROMs and the projects by the address, so it's the one every preview has had, and another only when a program that isn't
  the maker has it. One already open just shows its window; another build of it makes way; an old preview's black window
  is asked to be closed.
- It opens the person's own browser, where their projects are: Chrome, Edge, Brave and Vivaldi with a window of its own
  (`--app`), any other with a tab.
- Each page it gives says it's there and says when it goes (`/app/alive.js`, added after it): eight seconds after the
  last has gone the app ends. Till then its icon is by the clock, with Open and Close.
- With no `--site` it's 85 KB and opens the site beside it (a `site` folder, else its own folder): the one at the
  repository's root, for whoever downloads the repository.
- It isn't signed, so Windows asks the first time ("Windows protected your PC": More info, Run anyway).

`web/windows/test-exe.js` tries it under Mono. `icon.ico` is the editor's icon, drawn again by `make-icon.js` when that
changes.

## The pool

One uncompressed file, the last of the ROM layout (`mod_maker_pool`, `runtime/spec/mod_maker.inc`). The runtime
builds it empty; makerkit puts a project's pool past the ROM's last file (the ROM grows a megabyte at a time, up to
64 MB) and points the file table's row at it. It holds the header, the records, the text and the blobs.

Its header (`ModMakerHeader`, `runtime/src/mod_maker.h`, format 3) holds the magic `MKR3`, the runtime's id, the
pool's size, the maker's scenes (each one's file's place, its title's message and its draw config), the text bank, and
32 tables of records: one per kind of thing (`MOD_MAKER_TABLE_*`), each record a struct of its part's whose size the
manifest gives makerkit. An actor's params are its record's index.

The runtime reads the header once, as the title screen's scene is entered (`ModMaker_OnSceneEnter`), and the rest a
piece at a time (`ModMaker_Read`, `ModMaker_Record`). At 0x08A the header has `start`, the project's own (an
entrance; 0 with none), and at 0x08F `begin`, how a new file begins (`MOD_MAKER_BEGIN_*`): "How its game begins" above.
At 0x08C it has `testStart`, a test build's start (0 in a shared build), and `testFlags` (none yet: 0): "Test-play:
start here" above.

**The project's files.** Each scene file and room file is a file of the ROM of its own, not a part of the pool: a row
of the file table (dmadata), compressed with Yaz0 when that makes it smaller, so DmaMgr reads and decompresses it as it
does the game's own (a compressed file is read whole, so each needs its own row). The runtime keeps
`MOD_MAKER_FILE_ROWS` rows for them (4 scenes, each a scene file and up to `MOD_MAKER_ROOMS`, 32, rooms: 132): rows of
zeros after the table's end, which DmaMgr never reads (it reads the table up to its first row whose `vromEnd` is 0).
makerkit (`makerkit/files.py`, `rom.place`) writes a project's rows from the end's row on, the end after them, and
puts the files past the pool, each 16-byte aligned. A file's VROM is given as it's added, so a scene file names its
rooms' in its room list: the files take VROMs from the pool's plus 64 MB on (past anything the pool can reach), in the
order they're added; the header names each scene file's (its `vromStart` and `vromEnd`), and the runtime points the
game's scene table at it only if it's a whole row of the file table. Where scenes are drawn (`makerkit/scene.py`)
gives each file to the file table (`ctx.files.add(data, what)`, its VROMs back) and nothing else.

**Compression.** `makerkit/yaz0.py` writes Yaz0, the game's own file compression (`src/boot/yaz0.c` reads it): the
search for repeats is the standard library's zlib (raw deflate with a 4096-byte window and fixed codes, whose matches
all fit Yaz0's), and makerkit writes deflate's tokens again as Yaz0's, so only the tokens pass through Python. Its
ratio is the decomp's own compressor's (crunch64's) to within a tenth of a percent; it takes about 150 ms a megabyte
in CPython and 300 in Pyodide.

## What the core gives every part

- **Scenes.** `SCENE_MOD_MAKER_0` to `_3`, each with 32 spawns (`ENTR_SCENE_MOD_MAKER_n`, spawns 0 to 31: all an
  entrance's five bits of spawn have, `MOD_MAKER_SPAWNS`). The game's
  scene table is pointed at the pool's scene files when a project is there. Four, not seven: the save keeps scene
  flags for 120 scenes and the game uses 113; the other three are the trial build's, which `scripts/check.sh` builds.
  The header has room for seven.
- **Rooms.** makerkit writes each scene as the kit writes a scene of the mod's own (`makerkit/scene.py`, through
  `makerkit/rooms.py` and `tools/scenekit.py`: see below): rooms are boxes on a plan or drawn on a grid, joined by
  doors (`En_Door`, or `Door_Shutter` locked to a switch flag or the room's clearing; either locked by a small key, or
  the boss door by the boss key: the puzzles part's keys) with the rooms exactly a wall's width apart, exit pads on the
  floor that lead to a spawn of a project's scene, to an entrance of the game's, or back out the way Link came in.
- **Text.** The project's messages are in the game's own format, ids `0x4000` on (`MOD_MAKER_TEXT_FIRST`), found by the
  game's message lookup through the kit's hook (`ModHooks_FindMessage`). Not from `0x4E20`: the game reads every
  message from there as the credits'. A scene's title card is one of them.
- **Flags.** 119 flags of the project's own: 61 kept through the Song of Time and 58 for the cycle
  (`MOD_MAKER_FLAGS_KEEP` and `_CYCLE`), the runtime's place flags (`MOD_PLACE_FLAG_MAKER_*`): every place flag of the
  save's (`modSave.placeFlags`, 64 kept and 64 for the cycle) the runtime's parts and the trial build leave (the parts
  take one of each, a person's sale and an event's solving; `scripts/check.sh`'s trial copy, built on the runtime, two
  kept and five for the cycle). `core.py` writes their rows and the table that names each one's
  (`src/mod_maker_flag_rows.h`, for `sFlagRows`). A record names a flag as a `ModMakerFlag`: one of these by number, or a switch,
  chest, collectible or cleared flag of the scene it's in. `ModMaker_FlagGet` and `_FlagPut` read and write them.
- **Places.** Changes to the game's own rooms (a door into the project in South Clock Town, an enemy or a chest put into
  a room): up to 64 records for a scene (`MOD_MAKER_SCENE_LINES`), made into the place module's lines as the scene is
  entered (`ModPlace_AddLines`, the one addition to the kit's place module the maker needed). The core part makes the
  place module's own count of a scene's lines (`SCENE_LINES_MAX`, `src/code/z_mod_place.c`) that many more in the
  runtime, so a project's places all count beside the kit's own lines; at most 16 of them doors in one scene
  (`MODPLACE_EXIT_MAX`).
- **Blobs.** The blob table (`MOD_MAKER_TABLE_BLOBS`) holds data of any size a record points into (an icon, a
  texture): `makerkit/blobs.py`'s `blob(ctx, data)` puts bytes in it (16-byte aligned, the same bytes once) and gives
  the offset a record names; at run time `ModMaker_BlobRom(off, size)` (`mod_maker.h`) gives its place in the ROM for
  a DMA, checked against the table's end.
- **Start here and the live block.** A test build boots straight into a room with a new file in RAM, and
  `gModMaker.live` says every frame where Link is ("Test-play: start here").
- **Things.** `En_Maker_Thing`, the general thing: its look, motion and what touching it does (heal, hurt, rupees, set a
  flag) are its record; it can be there only while a flag is set, or be taken away for good once touched.

## Scenes as the kit writes them

Since round 2 of the data build the maker's scenes are the kit's own scene generator's. makerkit describes each scene
of a project as `tools/scenekit.py` describes one (`makerkit/rooms.py` translates its rooms, box or grid, its ways,
exits, spawns and the parts' things into a `scenekit.Scene`), checks it with the kit's own checks, and writes its files
with `scenekit.scene_files(scene, names)`, the scenes' binary backend (`tools/binkit.py`; docs/how-it-works.md,
"Scenes of the mod's own"). It gives (the scene file, [each room's file]), byte for byte what the kit's build makes of
the same description (`scripts/check.sh` holds it to IDO), with no compiler and no file read, so it runs in the browser
under Pyodide. The names are the manifest's `scene_names`, and the room list's ROM places are put in once the rooms'
files are placed (`scenekit.put_room_vroms`).

What the core keeps of its scenes, `makerkit/scene.py` says: 32 entrances each (`MOD_MAKER_SPAWNS`: entrance k is spawn
k, or spawn 0 past the scene's spawns), the clock first in every room's actors, the scene's kind its rooms' type, keep,
camera and sound, its music, and its exits through the project's entrances: `"back"`, a spawn of a project's scene or
an entrance of the game's. A part's thing is an actor of its room (an object of the game's keeps left out), and a
chest's switch flag its plain z rotation (`scenekit.Place`'s `raw`). A mistake is the project's, where it is: the
translator's at its room, cell, piece, door, spawn or put, the kit's checks refusing the scene at the room they name or
at the scene; the binary backend failing is an internal error, a bug of the kit's or makerkit's.

## The project file

    {"format": "maker-2", "name": "...", "about": "...", "playtest": "maker_core",
     "text": {"hall_title": "The Maker's Hall", "hello": {"text": "Hello!", "box": "plain"}},
     "flags": ["door_open", {"name": "pad_pressed", "cycle": true}],
     "scenes": [{"name": "hall", "title": "hall_title", "kind": "dungeon", "rooms": [...], "doors": [...],
                 "spawns": [...]}],
     "places": [{"what": "door", "scene": "SCENE_CLOCKTOWER", "room": 0, "pos": [x, y, z], "yaw": 157,
                 "to": {"scene": "hall", "spawn": 0}}],
     "start": {"scene": "hall", "spawn": 0}, "begin": "dungeon", "clock": "runs"}

`"begin"` and `"clock"`: "How its game begins" above.

Its format is versioned: `"format": "maker-N"`, N counting up as it changes (`makerkit/formats.py`). makerkit reads its
own format and every older one it has a way from (`MIGRATIONS`: for each older format, a function from one of its
projects to the next format's, run one after another before the check); a project of a newer format than makerkit's is
one clear error (`format-newer`: the app is older than the project). maker-2 is the first a project kept, so there's no
step yet.

The format is a JSON Schema (draft 2020-12), `maker/schema/`: one file a part, joined by relative `$ref`s
(`project.schema.json` the top; `common` the pieces every part shares; `room` a room, a box or one drawn on a grid
(its cells, its legend's brushes, its looks and pieces), and a scene's ways and spawns: the vocabulary of
`makerkit/rooms.py`'s notes; `put` the kinds a room's `put` can have, each its part's file's), every value with a
`description` the app can show as a hint. Nothing in it is from the game or a build: an actor, an object, a song or a
scene of the game's is its name's pattern, never a list of them (the runtime's manifest's). It's written from
`makerkit/schema.py` (`python3 -m makerkit schema --write maker/schema`), whose menus are the parts' own tables, never
by hand; and kept in step with makerkit by `maker/tests/` (`python3 -m unittest discover -s maker/tests`): the files
are makerkit's, every sample keeps to them (with `makerkit/schema.py`'s small validator, the standard library's), every
key makerkit reads from a project is in them and every key in them is read (a scan of the parts' reads), and a check
warns of a key the schema hasn't (`unknown-key`, where it is: a typo, or a newer format's).

The details are in each module's notes: `makerkit/project.py` (the file), `makerkit/rooms.py` (rooms, boxes or on a
grid, their ways and spawns), `makerkit/scene.py` (a scene as the core writes it), `makerkit/text.py` (messages),
`makerkit/parts/places.py` (places) and `makerkit/parts/things.py` (things). Each part adds its own kinds of thing to a
room's `put` list, and its own keys; a thing stands at its `pos`, or on a `cell` of a room on a grid.

Names are the game's: an actor by its `ACTOR_` name, an object by its `OBJECT_` name, a scene by its `SCENE_` name, an
entrance of the game's by its `ENTR_SCENE_` name without the prefix (`SOUTH_CLOCK_TOWN`), a song by its `NA_BGM_`
name. Places in a room of the game's are derived numbers (a spot, a yaw), never anything read from the ROM's bytes into
the project.

## Rooms on a grid

A scene's rooms can be drawn on a grid instead of as boxes. `makerkit/rooms.py` translates such a scene, and a scene
of box rooms, into a scene of the kit's own (a `scenekit.Scene`) and checks it with the kit's own checks; a mistake in
the project comes back as the project's error, naming its room and cell, never as a traceback of scenekit's. It uses
only the standard library and the kit's `scenekit`, `modelkit` and `texkit`, and reads no file on its way, so it runs in
the app's Pyodide too. Its notes are the whole vocabulary, precise enough for a schema. `python3 -m makerkit rooms
PROJECT.json` runs it from the command line and prints each room's numbers. The runtime's scene writer
(`makerkit/scene.py`) writes every scene through it, rooms on a grid and boxes alike.

    {"name": "gallery", "at": [600, 0], "cell": 100, "height": 300,
     "cells": ["PPPPP",
               "SaaaR",
               "aaaaa"],
     "legend": {"a": 0, "P": {"floor": 80, "look": "masonry"},
                "S": {"stairs": "n", "from": 0, "to": 80}, "R": {"slope": "n", "from": 0, "to": 80}},
     "look": {"floor": {"texture": "planks", "color": [150, 112, 76]}, "wall": "strata"},
     "pieces": [{"piece": "block", "cell": [2, 2], "wide": 70, "tall": 40, "deep": 70}]}

- A room's `at` is its north-west corner (x, z) and its `cell` the side of a cell (40 to 400 units). Its `cells` are
  rows of letters, row 0 along the north edge (-z) and each letter a column from the west; `.` or a space is no cell.
  Its `floor` is the height its cells stand on (0), its `height` its walls' (240), and `"ceiling": false` leaves it
  open to the sky (an outdoor scene's rooms have none).
- The `legend` says what each letter is. A number is a floor that high; `"pit"` is a hole whose floor voids Link out
  (he comes back where he came in); `{"slope": "n", "from": 0, "to": 80}` and `{"stairs": ...}` rise from one height to
  the other towards `n`, `s`, `e` or `w` along that letter's run of cells (no steeper than 0.75; stairs are steps of
  about 20, walked as a ramp); `{"floor": -120, "water": 0}` is water to swim in, its surface at `water`. `look`,
  `wall` and `surface` change a cell's look, the look of the walls round it and its floor's sound, and `"exit": TO`
  makes it a way out of the scene (`"back"`, out through the door Link came in by). A floor higher than the one beside
  it stands over it as a cliff.
- A look is a colour `[r, g, b]`, one of the kit's still textures by name (texkit's twenty-four: `masonry`, `rock`,
  `tiles`, `cobbles`, `ivy`, `snow` and the rest) or `{"texture": ..., "color": ..., "size": ...}`, and a room's `look` gives its
  floor's, its walls' and its ceiling's. Every texture is made by texkit, never taken from the ROM.
- `pieces` are ready pieces with their collision (`column`, `broken_column`, `block`, `wall`, `arch`, `stairs`,
  `spire` and `hut`, modelkit's; `statue`, `obelisk`, `pedestal`, `fountain`, `well`, `pavilion`, `crystals`, `boulder`,
  `tree`, `mushroom`, `fence`, `lamp`, `table` and `bookcase`, `makerkit/setpieces.py`'s, the maker's own), each on a
  `cell` or `at` a spot, with its sizes, its `yaw` and its look. A set piece has a look of its own where the project says
  none (a ruin has the room's walls'), and one with a second part (a fountain's water, a tree's leaves) its look as
  `second`. A new kind is a line of each of `setpieces.py`'s tables and its two shapes (what's drawn, what's solid), then
  the editor's words, sizes and drawing of it (`rooms/model.js`, `easy-parts.js`, `art.js`, `plan.js`). A piece stands on a flat,
  dry cell, inside its room and clear of its ways.
- A scene's `doors` join two rooms that meet along a side: `{"kind": "door", "rooms": [behind, facing], "at": [x, z]}`,
  its kind one of scenekit's (`door`, `shutter`, `hall`, `opening`) or `boss`, and its `lock` `"clear"`, `{"switch":
  n}` or `{"key": n}`. A door or a shutter locked by a key takes a small key, and the boss door, always locked, the boss
  key (docs/adding-things.md, "A new room", says how a scene of the mod's counts them). Two rooms that meet with no way
  between them, or whose walls stand closer than Link's push, are refused (two at heights that don't meet, one wholly over the
  other, may stand as they like).
- A scene's `spawns` are `{"room": "entry", "cell": [3, 3], "yaw": 180, "mode": "walk", "name": "POOL"}`, and a room's
  `put` list is the parts' things, made by a hook the caller gives (`translate(desc, put=...)`); without one, only
  `{"kind": "actor", ...}` is taken.
- Walking in, Link goes on about 50 by himself, and running up to 120, with no look for a wall: through one, he'd fall out
  of the scene. So with no clear floor that far ahead of a spawn (`WALK_IN`: a wall, a pit, a way out, a piece, a step up
  of more than 30), he stands there instead.

A box room (`"box": [x0, z0, x1, z1]`) translates as it is, so today's projects do too.

The sample `projects/rooms.json` is a keep of six rooms on a grid, reached by its door in South Clock Town and played
on its route, `maker_rooms` ("Testing"):

- **entry**: a tiled hall with two columns; Link's first spawn, where the door from South Clock Town comes in.
- **gallery**, through a wooden door: a platform 80 up along its north side, stairs up to it on the west and a slope on
  the east, a block and a broken column.
- **court**, through an opening from the entry: a ledge 100 up along its north side, a cliff below it and a slope up
  to it, a pit two cells square that voids Link out, a broken column and a stretch of ruined wall.
- **pool**, through a dark hall from the west end of the court's ledge: water 120 deep along its east side, its surface
  level with the floor round it (a body of water needs a floor beside it at most 14 over its surface, for Link to climb
  out onto), the small key on its floor in the north-west corner, and the scene's second spawn.
- **vault**, through a door locked by the small key at the pool's north-east corner: an arch and the chest with the
  boss key.
- **lair**, through the boss door from the vault: a spire, and the way out back to South Clock Town.

A dark hall makes the room ahead the current one only once Link is 150 past it, and keeps doing so while he's in its
reach (150 to either side of its middle): another way in that reach flips the rooms back as he goes through it, so the
pool's hall is at its west end and the door to the vault at its north-east corner. The keep's keys are its own, as every
maker scene's are (the core's `maker_keys`). The keep was first played as a scene of the kit's own built in a throwaway
copy (the rooms lane's proof, `maker/rooms-proof/`); the runtime's route took its place, and the proof is gone.
## The 3D view

The editor's 3D view of a scene's rooms (`web/editor/DESIGN.md`'s room3d) is drawn from `makerkit/preview.py`'s
answer, an app call (`APP_CALLS`: `scene` and `textures`) the editor's worker makes after each edit:

- `scene(S, project, scene, room=None)`: the scene as the game will draw it. Its rooms are makerkit's own translation
  (`rooms.Translation`, the build's, without the kit's checks and the parts' things, which are the check's), the kit's
  walls stood apart at its ways (`scenekit.Scene.stood`), and each face gets what the kit's writer gives the game
  (`scenekit.room_c`): its vertices' colours with the scene's light baked in (an outdoor scene, lit by the game's
  lights through the day, is drawn with the indoor light), `modelkit.planar_uv`'s texture coordinates, and texkit's
  textures as the RDP widens them (I4 for a still texture, I8 for a scrolling one; wrapped, and filtered bilinear as
  the game's setup draws a room). Its test reads back the room files the build writes (their display lists) and holds
  the preview to them, triangle by triangle. The answer (the module's notes have every field):
  - `rooms`: each room's index, name and pointer, whether it was read and drawn, its floor, top and bounds, its water,
    its grid (`cell`, `origin`, `columns`, `rows` and `cells`, the plan: the cell at x and z is column `floor((x -
    origin x) / cell)` and row `floor((z - origin z) / cell)`) or its box, and its triangles grouped by texture (a
    scrolling one's tint and speed with it): three vertices a triangle, as bytes, `positions` (int16 x, y, z, the
    game's units), `colors` (uint8 RGBA) and `uvs` (int16, 1/32 of a texel, as the game's `Vtx` has them);
  - `textures`: each one a group draws, its RGBA and size and how the game samples it (`wrap`: wrap, mirror or clamp;
    `filter`: bilinear or point);
  - `markers`: the spawns, the things put, the pieces (with their model's bounds), the ways (the rooms they join, the
    doorway's pos and yaw, its lock, its gap) and the exits (their cells and their floor's pads), each with its JSON
    Pointer in the project (`/scenes/0/rooms/2/put/1`), its room, pos, yaw and cell;
  - `ok`, `error` and `diagnostics`: a scene with a problem is drawn as far as it can be (a room that can't be read
    left out, a thing that can't be placed without its marker), its problems makerkit's, each where it is; `times`.

  With `room=n` one room alone is drawn (its walls as the whole scene has them), with its markers. An answer is kept,
  and a scene asked for again unchanged (an edit somewhere else) is the same answer.
- `textures(S)`: a 32-by-32 swatch of every texture a look can name, for pickers, and its `mean`: a face drawn with
  one is its colour brightened by 1 / mean, times the texel.

The command line:

    cd maker
    python3 -m makerkit.preview projects/rooms.json --scene 0 [--room n] [--out FILE.json] [--textures]

writes the answer as JSON, its bytes `{"$bytes": base64}` (`--runtime`, `out/runtime.json` by default): a fixture the
editor's page `web/editor/dev/room3d.html` shows (`?fixture=FILE.json`, or `?pyodide=` and the build page's folder to
run makerkit itself). The rooms sample's scene (six rooms, 619 triangles) takes 23 ms in CPython and 43 ms in Pyodide,
each room alone 6 to 8 ms and 12 to 26 (the machine shared), an answer kept under 3; the first call in a process also
makes the textures (0.2 s in CPython, 0.7 s in Pyodide), which `textures(S)` at the worker's start would make then. A
room of 40 by 40 cells each a height of its own (7,896 triangles) takes 131 ms in CPython, and draws in eight calls.

The component, `Room3D` (`web/editor/src/rooms/room3d.js`), takes the answer as plain data and answers through
callbacks: `` html`<${Room3D} preview=${answer} room=${null} selected=${ptr} onPick=${f} onReady=${g} />` ``.

- `preview`: `scene()`'s answer (its bytes Uint8Arrays, as the worker gives them); `room`: a room's index (it alone),
  or null (the whole scene); `selected`: a pointer, its marker boxed (a pointer inside a marker's, one of its fields,
  is the marker's; a room's pointer, or another inside the room, marks the room).
- `onPick({ptr, type, room, cell, pos})`, on a click (a press that hardly moves: a drag orbits): the marker under the
  pointer (its pointer and type, its room, its cell, the point), else the cell (the room's pointer, type `"cell"`, the
  room's index, `[column, row]` or null in a box room, the point: a floor's cell is the one under it, a cliff's or a
  wall's the one it's the side of, or for a room's outer wall the one it faces), else all null.
- `onReady(handle)`, after each answer is drawn: `render()`, `stats()` (draw calls, triangles), `screenOf([x, y, z])`
  (where a point is on the page), `floorAt(room, [column, row])` (the point on a cell's floor), `pickAt(x, y)` (what a
  click there picks), `pixels()`, `selected()`, `fit()`.

It orbits (a left drag), pans (a right drag) and zooms (the wheel, toward the pointer), and draws as the N64 does: each
vertex's colour times its texture, nothing converted (the colours are the game's numbers: given to three as linear, its
output linear), faces from the front only (`G_CULL_BACK`: a room seen from outside shows its inside), no light or fog of
its own, the see-through water after the solid faces and scrolling at the game's 20 frames a second. The rooms'
triangles are merged by texture across the rooms drawn (the rooms sample: 10 draw calls for its six rooms, and one a
marker, two a locked way's). It follows its box's size and frees its WebGL context when it's unmounted. three.js is
vendored as the editor's other libraries are (`web/editor/vendor/README.md`), and imported from `src/lib/three.js`.

## The game's rooms

A project's places (`"places"`: a door into the project, a thing put in, an entry left out) are in the game's own
rooms, each at a spot and a yaw. A maker can't type a spot: the editor shows the room from above and they click on its
floor (`GameRoomPicker`, `web/editor/src/places/picker.js`). The room is read from the maker's own ROM in the page, by
`makerkit/gameroom.py` in the editor's worker (`kit.call("gameroom.room", scene, room)`), the same in CPython:

- `scenes(S)`: every scene of the game's a place can go in, each with its id, its number of rooms and its name for a
  maker (its first entrance scene's: `SCENE_CLOCKTOWER` is "South Clock Town"); the runtime's and the maker's own
  scenes are left out, a place being a change to one of the game's. It needs no ROM.
- `room(S, scene, room)`: the room as the picker draws it. Its collision: its vertices, its triangles and each one's
  kind (floor, wall or ceiling by its normal, as BgCheck sorts them), with the loading zones and the floors that void
  Link out; its bounds; its water boxes; the scene's spawns in it (by the scene's entrance list), its actors and the
  doors into it, each by its manifest's name with its place and yaw (degrees as a place's: 0 faces +z, 90 faces +x).
  A scene's collision is one for all its rooms: in a scene of several, a room's triangles are the scene's whose
  middle is over the room's own drawn triangles (its shape's display lists, in cells of 100, at their heights). A few
  tiny rooms have none (what's drawn there stands on an actor of its own), and the picker says so. Each answer is
  kept for the ROM, so a room asked again comes back at once.

Where each scene's files are is the runtime's manifest's: `game_scenes` (each scene's file and its rooms' as rows of
the plain ROM's file table, and its entrance scenes' names) and `game_files` (how many rows the table has), from the
decomp's own list of the ROM's files in their order (`baseroms/n64-us/segments.csv`), checked against your ROM as the
runtime is built (`runtime/manifest.py`, with `gameroom.check_rows`: the table's length, and every scene's room list
naming its rooms' rows). The rest is read from the ROM as the game reads it: its file table, Yaz0 (`yaz0.decompress`,
which can stop at a file's start when that's all it needs), each scene file's header (its room list, collision, spawns,
entrance list and doors between rooms) and each room file's (its actors, its shape). A ROM whose file table isn't the
plain game's (the runtime's, a project's) is refused, and only numbers and the manifest's names come out, never the
ROM's bytes. South Clock Town's room takes about 10 ms in CPython and 25 in Pyodide the first time (the file table
read with it), the same answer; every room of every scene (299) about 1.3 s in CPython and 2.2 in Pyodide.

    python3 -m makerkit.gameroom YOUR_ROM.z64 --scene SCENE_CLOCKTOWER --room 0 [--runtime out/runtime.json] [--out FILE]

prints a room's answer (with no `--scene`, the scenes'), or writes it: a fixture for the picker's page
(`web/editor/dev/places.html?fixture=...`). It's read from your ROM, so it stays out of the repository (in /tmp, as the
play test's frames do).

The picker shows floors shaded by height (low blue-green to high sand), walls as lines, loading zones in yellow,
floors that void Link out in red, water in blue, the spawns as green arrows, the doors as orange squares and the actors
as pink dots (each's name on hover, with the floor's height under the pointer). A click on a floor sets the place's
`pos` there, its y the floor's (the highest under the pointer; a click again at the same spot takes the next floor
down: the ground under a bridge), and a drag from the place's mark sets its `yaw` (Shift: in steps of 45); the wheel
(or + and -) zooms, a drag (or the arrows) pans, Fit (or F) fits the room again, and the view is fitted to each new
room and follows its box's size. It takes plain data (`room`, the answer; `value`, `{pos, yaw}`; `others`, the
project's other places in the same room, `[{pos, yaw, name}]`, drawn as rings with a tick for their facing) and answers
through `onChange({pos, yaw})`, once a click or a drag, for the Places view (`web/editor/src/map/places.js`) to wire to
the store. `floorAt` and `floorsAt` (the floors at a point, the
highest first) are exported with it.

## Checks and the meter

A check (`makerkit.check(project, runtime)`, `python3 -m makerkit check`) reads the whole project in one pass and
reports every problem it can find, each a diagnostic:

    {"level": "error" or "warning", "code": "room.box", "path": "/scenes/0/rooms/2/box",
     "message": "scene 'keep', room 'vault': its box is [x0, z0, x1, z1]"}

`path` is the JSON Pointer (RFC 6901) of the project value it's about, so the app shows it where it is; `code` a stable
short name (a topic and a key, `room.box`, `thing.motion`, or a name of its own, `flag-unknown`, `too-many-flags`);
`message` the plain words makerkit has always said. It goes on past an error wherever the rest can still be read: each
text message, flag, scene, room, door, exit, spawn, put, place, item, card, phase, talk node, stretch of hours and shop
item is read on its own, and one that can't be is its error and left out (what names it says nothing more). A scene
that can't be read at all is one error. A value of the wrong kind that the code reads before it checks it (a word
where a number goes) is an error where it is (`<topic>.unreadable`), never a crash.

How a module reports (`makerkit/base.py`): what reads the project says where it's reading, `with at("rooms", 2):` (the
keys added to the path while the block runs) or `with guard("rooms", 2, topic="room"):` (the same, and an error inside
the block is kept and the check goes on after it); `need(cond, text, key=..., code=...)` raises an error about the
value at the path plus `key`, `warn(text, key=..., code=...)` keeps a warning there. A new module (the room
translator, a new part) reports through these, nothing else.

### The meter

A check also measures the project against the game's memory (`makerkit/meter.py`) and puts its readings in the check's
`"measures"` (`--json`; `--meter` prints them as lines). A reading is `{"used": n, "limit": n, "share": s}`: one past
80% of its limit (`WARN`) is a warning where it is (`meter.<what>`), one past the limit an error. A room's have `empty`
too, what a room with nothing in it uses (a dungeon's object space is 62% taken by the game's own): the editor's
fullness bar runs from there. Every limit and size
is the runtime's manifest's, read from the build by `runtime/manifest.py` (each actor's overlay and instance, each
object's size, play's arena, the object space, the collision's budget, the interface's parameter_static), never typed
in; a manifest without them (an older runtime) gives one warning, `meter.runtime-old`, and no readings.

- Each room's `heap` is the actors' heap: its actors (each kind's overlay once, each one's instance, every block with
  its node), the doors that touch it, what its things spawn as the game runs (a boss's summons and its reward: a part
  says so with `ctx.at_run_time(actor, count)` as it writes the room), Player and Tatl, and what Link can still bring
  at any moment (a bomb and its blast, an arrow and a fire arrow, a spin attack and its dust: `BURST`), against what
  play's arena has left once the scene's own files are in. `heap_door` is the same with the room on the other side of
  each of its doors in too (the largest). `objects` is the object space: gameplay_keep, the dungeon keep in a dungeon,
  Link's object, the room's objects, the objects of what its things spawn, and the largest item-get object (an item
  Link is given is shown by its object); `object_slots` counts its slots. A room a dark hall joins to another counts
  both rooms' objects and their things' (each once) where that's more, its reading naming the other room (`"hall"`):
  in a hall's middle the game has the room ahead's objects in while either room is the current one, and a room Link
  turns back into there keeps them (the room ahead's list is read once, as it loads: `EnHoll_VisibleIdle`). A room
  with no object list of its own (its header has no object list command: nothing in it needs an object) keeps the
  list of the room Link came from, so it counts the largest of the rooms it's reached from, through rooms like it,
  its reading naming that room (`"kept"`; found by the cutscenes sample's hall, where the foyer's person's object
  stayed).
- Each scene's are `room_buffer` (its largest room, or the largest pair of rooms a door joins), `collision_nodes` (the
  static collision's lookup at most, against what `BgCheck_Allocate` leaves of its budget), `collision_verts`,
  `rooms`, `spawns`, `exits` and `doors`.
- The project's are `flags` (kept, and for the cycle), `items` (slots), `messages` (text ids), `widest_line` (against
  its box's most) and `scenes`.

The meter is proved in the emulator. Every sample's route ends with the step "maker: each room's memory, against the
meter", which looks at the heaps in each maker room the route goes through (every 20 frames: the actors' heap's whole,
its lowest free, the object space's most and the objects in it), notes the meter's numbers beside the game's, and
fails if the meter leaves more of the heap free than the game had, or counts less of the object space. On the samples
(runtime 0x128F0DE7, bytes; the meter's heap through the room's worst door):

| Sample, room | Heap: meter, used of left | game, used of its whole | free: meter, game | Objects: meter, game |
|---|---|---|---|---|
| core, annex 0 | 115,488 of 1,694,384 | 32,432 of 1,694,912 | 1,578,896, 1,662,480 | 731,184, 722,992 |
| core, hall 0 | 125,152 of 1,690,544 | 40,112 of 1,691,088 | 1,565,392, 1,650,976 | 875,184, 866,992 |
| core, hall 1 | 125,152 of 1,690,544 | 41,264 of 1,691,088 | 1,565,392, 1,649,824 | 875,184, 866,992 |
| puzzles, keep 0 | 232,576 of 1,688,336 | 70,272 of 1,688,864 | 1,455,760, 1,618,592 | 908,784, 900,592 |
| puzzles, keep 1 | 232,576 of 1,688,336 | 134,384 of 1,688,864 | 1,455,760, 1,554,480 | 964,416, 956,224 |
| puzzles, keep 2 | 226,752 of 1,688,336 | 84,064 of 1,688,864 | 1,461,584, 1,604,800 | 923,744, 915,552 |
| puzzles, keep 3 | 163,392 of 1,688,336 | 89,840 of 1,688,864 | 1,524,944, 1,599,024 | 908,240, 900,048 |
| puzzles, keep 4 | 161,312 of 1,688,336 | 81,392 of 1,688,864 | 1,527,024, 1,607,472 | 923,744, 915,552 |
| puzzles, keep 5 | 161,312 of 1,688,336 | 83,552 of 1,688,864 | 1,527,024, 1,605,312 | 939,888, 931,696 |
| puzzles, keep 6 | 155,632 of 1,688,336 | 71,792 of 1,688,864 | 1,532,704, 1,617,072 | 906,832, 898,640 |
| people, square 0 | 157,456 of 1,691,696 | 82,624 of 1,692,224 | 1,534,240, 1,609,600 | 1,128,352, 1,126,224 |
| boss, keep 0 | 203,424 of 1,690,064 | 39,968 of 1,690,592 | 1,486,640, 1,650,624 | 875,184, 866,992 |
| boss, keep 1 | 203,424 of 1,690,064 | 116,848 of 1,690,592 | 1,486,640, 1,573,744 | 1,002,272, 994,080 |
| items, hall 0 | 124,112 of 1,693,072 | 69,856 of 1,693,600 | 1,568,960, 1,623,744 | 875,184, 866,992 |
| items, vault 0 | 138,048 of 1,694,304 | 68,080 of 1,694,832 | 1,556,256, 1,626,752 | 753,968, 745,776 |

What the numbers say. The meter's limit is 528 bytes under the heap the game had in every scene: its model of play's
arena (the kit's `tools/mod_memory.py`, less the collision's budget, parameter_static, the scene file and the room
buffer) came out 480 to 496 bytes over the game's, and `ARENA_SLACK` (1,024) is kept for that. Its use is 55 to 164 KB
over the game's: before `BURST` and the things' spawns were counted it was up to 31 KB under (the items' uses, a
boss's summons and reward, the actors' own allocations), and the burst, which the route never brings, is 86 KB; the
rooms a door joins are counted together. Its objects are the game's exactly, past the item-get object it counts in
every room (8,192 bytes, of which the people's heart piece took 6,064); the boss's room has its summons' object, its
reward's heart and its blue warp's, which the game loaded as the fight went on. A check of each sample takes 2 to 7 ms
in-process (CPython; the meter under 1 ms of it): the schema's walk for unknown keys takes the most, then the items'
icons and the text's encoding.

## The Lantern Keep

`projects/lantern.json` is a whole little dungeon, ten to fifteen minutes for a player, made only of what the editor's
simple mode offers: seven rooms on a grid with heights and looks, the game's songs (the keep's Ikana Castle, the boss's
own theme), the scene's title card and the boss's. It's the welcome's first example in simple mode ("A finished dungeon
to play", its card drawing the hall), and it's played on its route, `maker_lantern` ("Testing"), from South Clock
Town's door to the boss's defeat and back out. As a player meets it:

- **gate**, through the project's door in South Clock Town: Wick, the old lamplighter, says the beast Cinderjaw ate
  the keep's flames and sends Link for the Ember Rod; two pots, and the gate's way back to the town in its corner.
- **hall**, through a wooden door: a gallery 80 up along its north side, stairs up to it at both ends, columns, a
  signpost (the crypt west, the works east, the lantern hall up the stairs), pots. Its east door is locked by a key.
- **crypt**, through bars on the hall's west side: a floor 80 down, steps into it, two chuchus, two keese and a deku
  baba. The bars shut behind Link while they stand; beaten, the bars open and a chest appears with the small key.
- **works**, through the door the key opens: a floor switch, a ledge 120 up along the east wall (too high to climb),
  a second switch on it, and a small push block. Shoved twice up against the ledge it's a step: up the block, up the
  ledge, the second switch, and the event that opens the bars to the treasury (with a chime and a look at them).
- **treasury**, through those bars: a dais up steps, a lit torch, the **Ember Rod** (the project's item: a fire shot
  that lights torches from afar) and a chest of 20 rupees.
- **lantern hall**, through a shutter from the gallery's west end: a pit across the room, and two lanterns past it that
  only the rod's flame reaches. Both lit, a big chest appears with the boss key.
- **lair**, through the boss door at the gallery's middle, which the boss key opens (and keeps) and which shuts behind
  Link: Cinderjaw, its title card and theme, a boss of two phases (a charge, a volley and a slam dealt in turn, then
  from half its health a shuffled deck, its pauses shorter); beaten, a heart container, a healing crystal and a blue
  warp back to the gate, where Wick thanks Link with a piece of heart.

Where simple mode's reach shaped it: the Ember Rod lies on the dais, not in a chest (it was made when a chest held only
the game's items; a chest can hold one of the project's now, "Items", and the sample is kept as it's played); and the
gate's way back is an exit brush (simple mode's Exit tool paints one: "A way out").

Its check takes about 420 ms in-process (CPython; 1.4 s in the editor's Pyodide), where the other samples take 12 to
230: half of it the kit's way-wall check of the hall's walls, five ways in them. The format test holds it to a budget
of its own (`QUICK_MS_OF` in `tests/test_format.py`), the other samples to `QUICK_MS`.

## The templates

Four samples are the welcome's templates (`EXAMPLES`' `template` in `web/editor/src/easy/welcome.js`): the classic
shapes of a Zelda dungeon, offered as "Or start from a dungeon's shape". One opens as a new project of the maker's own
(`newFromTemplate` in `src/app/files.js`: no file name, so Save asks for one and never writes over it), its toast
"Started from ..." with Undo as an example's. Each is made only of what simple mode offers, checked and built like every
sample (the format test, the editor's byte-for-byte build, the smoke test's rooms), and has no play test route of its
own (`maker/test.sh` writes it only):

- **A dungeon of keys** (`keys.json`): a foyer and a great hall of four columns with a way into each wing; the west
  arena's bars shut until its creatures are beaten, then a chest gives the first small key; it opens the east works,
  where two floor switches (one on a ledge, reached by the small push block) open the vault and its second key; that
  opens the treasury and its big chest's boss key, for the hall's great door and the Warden.
- **A tower to climb** (`tower.json`): the base, a hall whose long stairs rise 200 to a gallery, the ledges room 120
  higher again (the push block shoved twice north against the ledge is the step), the big chest's boss key on the
  ledge, and the boss door to the crown at the top, where Skyfang waits.
- **A sunken temple** (`sunken.json`): the shore, a cistern with a pool round an island and the small key's chest on
  the island, a flooded hall whose far floor switch opens the sanctum (with a chime and a look), its boss key, and the
  boss door down to Murkmaw in the depths. Each pool's surface is level with the floor round it, for Link to climb out.
- **A hidden grotto** (`grotto.json`): one small cave of rock, three creatures, and a chest with a piece of heart that
  appears once they're beaten.

Each comes in by the samples' door in South Clock Town and goes out by its way back. The dungeon of keys checks in about
as long as the Lantern Keep and is held to its budget (`QUICK_MS_OF`).

## The game's temples

Beside those shapes the welcome offers every dungeon of both games ("The games' dungeons", a tab for each game). Majora's
Mask's sixteen: its four temples, and the smaller ones, from the way to Clock Town to the Moon with its four trials. For
a maker with that game's ROM too, Ocarina of Time's sixteen: its eight dungeons, Ganon's Castle with its tower, and the
smaller ones (the Bottom of the Well, the Ice Cavern, the Thieves' Hideout, the Gerudo Training Ground, the escape from
the castle, and two tombs). None is a sample, and nothing of one is in the repository or the site: `makerkit/temple.py`
reads a dungeon from the maker's own ROM in the worker (`kit.call("temple.temple", id)`, 1 to 5 seconds) and answers an
ordinary project of what a maker has: rooms on a grid, slopes, pools and pits, the maker's doors and locks, chests,
switches, gates, torches, creatures and a boss. It opens as a new project with no file name, like a template
(`web/editor/src/easy/temples.js`); with no copy of the game chosen, its card asks for one first. The project a temple
makes is the maker's, on their computer: never put one in the repository, the site or a package.

What's the game's: each room's shape, heights and pools (on cells of 60, its heights brought to a few levels), which
rooms its doors join, their locks, where the small keys, the boss key and the temple's treasure lie, what waits for a
switch or a cleared room, its bars and gates on the switches that raise them ("Things that move"), its crystal and eye
switches where they hang, its guards on their beats, its creatures where the maker has them, its song. What's the maker's
own instead:

- where the game asks for a form, a flower, the hookshot or a lift, there's a slope, a walkway or a pair of stair pads;
- two rooms that overlap in the game, or a tall room's storeys, stand apart, joined by stair pads;
- a map, a compass and stray fairies are rupees, for they belong to the game's own temples;
- Stone Tower is two dungeons, the second the temple turned over, with a pad from the light arrows' room to it.

**Their bosses are the games' own fights** ("The game's own fights"), the small ones where they are in the temple. A big
one is in its own room of the game's, at the end of the way that leads there, in a scene of its own
(`makerkit/lairs.py`): at the game's own size and place, its floor's heights and slopes, its water, its walls and
floors papered as the game's are, its pots and its flowers, on cells as small as let it fit in one room, so that every
cell of it can be painted over; what Link climbs there he climbs here (the island in Volvagia's lava, the sides of
Ganondorf's pillar). `kit.call("temple.own_room", fight)` is that room alone, for any project
(`{"scene", "name"}`). Link begins each dungeon with what he has by then in the game's usual order,
and never what the dungeon itself gives (`makerkit/temple_links.py`; "What Link begins with").

Ocarina of Time's come by the same road: `makerkit/ootroom.py` reads a room of it (through `oot.py`) as `gameroom.py`
reads one of Majora's Mask's, its doors, chests, switches and creatures given as the ones of Majora's Mask they're like,
and `temple.py` does the rest. They look and sound like that game: its own walls and floors ("Ocarina of Time's floors
and walls"), its songs, and its bosses and creatures, by their own code ("Ocarina of Time's creatures"). So a game made
from one needs both ROMs to be played whole. Picking one in the welcome asks for both copies. Besides the above, in them:

- an item Majora's Mask hasn't got is the one that does most like it (`ootroom.ITEMS`: the slingshot is the bow, the
  boomerang and the longshot the hookshot, the hammer and the gauntlets the Goron mask, the iron boots the Zora mask,
  the hover boots the bunny hood);
- a creature is that game's own (`ootroom.CREATURES`), but for the two whose code asks too much of that game's Link and
  rooms: Dark Link and the Big Octo are the maker's fights with their bodies ("Bodies and attack cards"), and a Gerudo
  who guards is the maker's guard;
- silver rupees are rupees to pick up, and what they opened is a switch in their room;
- what waited for a thing of that dungeon's own (its water's level, its statues, a song) waits for the room's creatures
  instead, or for nothing; the Water Temple's water stays where it is;
- the Forest Temple's boss key, which that game puts nowhere a room lists, is in its farthest room;
- Ganondorf is at the top of Ganon's Castle, and Ganon at the end of the escape from it.

**What else the games have in them** is put back last (`makerkit/temple_props.py`): lifts, boats, lily pads, boulders,
traps, flames, webs, ice, barrels, grass, trees, animals, drips and sounds, each a thing like any other of "The game's own
things" below, to be moved and changed or taken out. What an actor of the game's is comes from its params (`READ`; one of
Ocarina of Time's by the one of Majora's Mask's it's like, `ootroom.LIKE`), a lift's or a boulder's path is moved onto the
room's cells and cut where it can't go, and a chest the game has in a ring of fire has one. Each takes the free place
nearest its own, never in the only way on, by a door or a stair, where a boss is fought, or past the memory a room has for
them; what has no place left near its own is left out (what stands on an upper floor or a deep pool's bed, which a maker's
room hasn't got). That's 1,042 of 1,366.

Link comes in facing a clear floor (`Writer.face`): the game walks him in by himself, through a wall if there's one ("Rooms
on a grid").

A floor longer than a room can be (a boat's river) is cut in two, joined by stair pads; and where a dungeon comes to
more than 32 rooms its storeys that hide the least of each other are made one again (`Dungeon.narrow`, `.fold`). A
scene may have 6144 collision polygons (`scenekit.STATIC_POLYS_MAX`), for the Fire Temple comes to 5900: the game's own
Great Bay Temple has 4357, and what's truly short, the nodes and vertices, is measured on its own (under 55% there).

The smaller ones (`"small": True` in `TEMPLES`) have a say more in their lines, each explained there: scenes joined into
one (`joined`: the Moon's trials, a palace's halls), walls and fences of the game's own that aren't in its floor (`blocks`),
the ways out the converter can't read from the scene. The Pirates' Fortress, the Deku Palace and the Thieves' Hideout keep
their guards: creatures that walk their beats and send Link back to where he came in ("Creatures").

What's promised of each, and held by `tests/test_temples.py` (with your ROM, and MOD_OOT_ROM for Ocarina's):
makerkit's check has nothing to say of it (but that a big one has nearly as many rooms as a project can);
every door, stair, chest and switch is reached on foot from every way in; there's nowhere to fall and not come back
from; and it can be finished whichever doors the small keys are spent on (a lock that would break that is taken off,
and the answer's `notes` say so). The editor's `tests/easy-temples.js` opens one from its card and builds it. For the
smoke test, write the projects somewhere outside the repository and name them:

```sh
python3 -m makerkit.temple YOUR_ROM.z64 --runtime out/runtime.json --out /tmp/temples   # from maker/
#   --oot YOUR_OCARINA_ROM.z64 for that game's sixteen too; an ID (forest) for one alone
maker/smoke.sh /tmp/temples/*.json
```

Its method is `temple.py`'s own docstring. Another scene of the game's is a line of its `TEMPLES`, once the test above
passes on it.

## Testing

    maker/test.sh [--rebuild] [--frames] [PROJECT.json ...]

builds the runtime if `maker/out/` has none, writes each sample project into it, and plays it in the emulator on its
route (its `"playtest"`), from the runtime's scratch copy. The routes are the runtime's play test parts
(`runtime/tools/playtest/route_parts/`), put after the kit's own routes, all in one namespace (a part's helpers are
named for it, and the core's, `maker.py`'s, are every part's): `maker_core`, `maker_puzzles`, `maker_moves`,
`maker_people`, `maker_boss`, `maker_fights`, `maker_items`, `maker_gear` and `maker_cutscenes`, each part's in its
section below, `maker_rooms`, the rooms on a grid's (`projects/rooms.json`: "Rooms on a grid" above), and
`maker_lantern`, the finished dungeon's (`projects/lantern.json`: "The Lantern Keep" above), which leans on all of
theirs. A step run alone (`--only`) plays from South Clock Town without the steps before it, so a step inside a project
is re-run with its whole route. The core's route,
`maker_core`, plays `projects/core.json`: the project's door in South Clock Town, its first scene with its own title
card, its things as their records say, the door between its rooms, a thing touched for rupees, a pad that sets a flag
and shows a thing (the project's 33rd kept flag, its place flag's row read: past the 32 the runtime once kept), an exit
pad into its second scene at the spawn it names (the annex's 17th, its entrance the save's: past the 16 a scene once
had), and the way back out to the town. `maker_rooms` walks every
room of the keep and every way: the gallery's stairs and slope, the court's pit and back, its cliff and the slope to
its ledge, the pool's swim and the small key, the door it opens, the boss door locked and then opened by the vault's
boss key, the lair's way out to the town, and the keep's second spawn. Every route ends with the meter's step, "maker:
each room's memory, against the meter" ("Checks and the meter"). With the core sample, `maker/test.sh` also writes its
test build into its second room (`out/core-start.z64`) and plays it on `maker_start` ("Test-play: start here"), and the
sample as a game that begins in it and as one that begins in Clock Town (`out/core-begin.z64`, `out/core-town.z64`),
played on `maker_begin` and `maker_town` ("How its game begins").

`python3 -m unittest discover -s maker/tests` (from the kit's root) tests the project's format (`test_format.py`:
with a runtime, a project at each of its counts, the items, the kept and cycle flags, a scene's spawns and the
places in one of the game's scenes, fine, and one more refused where it is, in words naming the count), how its game
begins and its clock (`test_begin.py`), test builds (`test_testplay.py`: a shared build's header keeps 0 and its bytes, a test build's names its start and differs in
nothing else, a room's added spawn on its free floor facing its door, the project's start, each test that can't be an
error at `/test`, the smoke test's plan with every room of every sample, and rooms past a scene's spawns spread over
builds), the meter against the ways (`test_meter.py`: a room a dark hall joins counting both rooms' objects where an
opening's counts its own, an error at each when they're past the object space, and the boss door's object at the head
of both its rooms' lists, the meter's and the room files' written), the cutscenes (`test_cutscenes.py`: the sample's
films as records, a once film's kept flag, the film's actor put for a door's, an event naming its film, the words that
close by themselves a copy with a fade, a stop motion film a clip a doll, a moving pose's places and turns, the mistakes
where they are, and a room with no object list keeping the last room's), the game's models (`test_game_models.py`: each
with what the picker and the runtime need, every setting of a thing's and a person's, the mistakes by their key, the
editor's tables against makerkit's, and, with `MAKER_ROM`, one in eight read), Ocarina of Time's (`test_oot.py`, with
`MOD_OOT_ROM`) and the 3D view's data (`test_preview.py`):
every
sample's scenes previewed, each marker's pointer a thing of its kind, each room's triangles inside it, and the
preview's triangles and texels those of the room and scene files the build writes, read back.
`node maker/web/editor/dev/test-room3d.js [--pyodide DIR] [--shots DIR]` draws each sample's scenes with `Room3D` in
headless Chromium (Playwright): a canvas that isn't empty, clicks on known cells and markers answered with their cells
and pointers, its box's size followed and its context freed; with `--pyodide`, makerkit's preview run in the page, the
same answer as the command line's, and its times.

`python3 maker/test_makerkit.py` tests what makerkit does without a ROM, in under a second: Yaz0 read back as the game
reads it, a project's files placed in a made-up runtime ROM (their rows, the ROM grown, too many refused), and one patch
composed from a made-up `runtime.bps` with every kind of action, applied by makerkit and by Floating IPS.

`python3 -m unittest discover -s maker/tests` also reads the game's rooms from a made-up ROM (`test_gameroom.py`: a
file table, a scene and two rooms, one Yaz0), and with `MAKER_ROM=YOUR_ROM.z64` from yours: the manifest's rows
against it, every room of every scene, South Clock Town's within its time and every sample's door in it on a floor.
`node maker/web/editor/dev/test-places.js --rom YOUR_ROM.z64 [--pyodide DIR]` tests the place picker on its page in
headless Chromium, on fixtures written from your ROM into /tmp: South Clock Town drawn, the samples' doors on its
floors, a mark named on hover, a click on a floor answering a spot on it (and the floor below on a click again), a drag
from the mark turning it each way, the wheel's zoom about the pointer, a pan, a resize, a room of a scene of several
and Termina Field drawn; with `--pyodide`, South Clock Town's room read in Pyodide (the build page's makerkit.zip),
timed, and CPython's answer. Its screenshots show the game's rooms: they stay in /tmp.

`node maker/web/test-page.js --rom YOUR_ROM.z64 --pyodide DIR` tests the build page in headless Chromium (Playwright,
installed already), served from a local `http.server` with a local copy of the page's Pyodide version (its npm
package, unpacked, in DIR): each sample's scenes with rooms on a grid translated with the kit's checks and written by
the binary backend in the page, their bytes CPython's (a scene that can't be written alone, needing the rest of
its project, failing alike in both); a file that isn't the ROM refused, your ROM chosen; every sample
checked in the page, the check CPython's (every diagnostic, its place, the meter's readings) and shown (each problem
where it is, errors first, a line on the meter for each room); every sample the command line builds built in the
page, its patch saved and compared byte for byte with `python3 -m makerkit build`'s, and one it refuses refused by the
page's check; a broken project (a sample with mistakes put in) shown with each of its problems where it is; and, with
`--oot YOUR_OOT_ROM.z64` (or `MOD_OOT_ROM`), one with Ocarina of Time's models refused, then built, alike. It
prints the times: Pyodide's start, the load, the kit's modules' import, the grid scenes' translate and backend (the
first in the process and again, in the page and in CPython), the ROM's check, and each sample's check and build.

`node maker/web/test-play-page.js --rom YOUR_ROM.z64` tests the player's page in headless Chromium (WebGL 2 by
SwiftShader, for the emulator): a file that isn't the game refused, your ROM taken (and taken alike as a .v64), the
core sample's patch (the command line's, `python3 -m makerkit build ... --rom`) refused with one byte changed, then
applied in the page and its saved game file the command line's ROM byte for byte; Play here booting it (its frames
going on, RDRAM found, the pool's header read in), Start again rebooting it, Stop playing; the ROM kept through a
reload; no page errors, and nothing fetched from outside the page's server. With `--oot YOUR_OOT_ROM.z64` (or
`MOD_OOT_ROM`), a dungeon with Ocarina of Time's models too (`tests/ocarina.json`): its step shown, the game made
without it (crystals), then with it, byte for byte the command line's filled game. About 20 seconds; the whole games it
writes in its work folder are deleted at its end.

`node maker/web/test-site.js [--pyodide DIR] [--shots DIR]` builds the site into /tmp and serves it as GitHub Pages
does, under `/MadMoonMaker/`: every page opened with no page error and its pictures drawn, every link and resource
inside the site found (an anchor too; `play/` and `emulator/` allowed missing until the play part is in, by the list
at its top), the manual's contents and its Back and Next in order, the front page light and dark, Open the maker
reaching the editor, a missing address answered by the 404 page with its links working from any depth, the editor's
name and Help's footer (the version, the manual), and no sideways scroll at a phone's width. No ROM is needed.

`node maker/web/editor/test-editor.js --rom YOUR_ROM.z64 --pyodide DIR` tests the editor the same way: every sample
opened, shown and checked, edited, undone and redone, its mistakes shown where they are, built the same as the command
line byte for byte, saved and opened exactly, autosaved, and each part's test (web/editor/README.md, "Testing").

## The smoke test

    maker/smoke.sh [--rebuild] [--fights] [PROJECT.json ...]   (maker/projects/*.json when none is named)

puts Link in every room of every scene of each project, in the emulator, and lets the game run a little. For each room
it checks that the room arrived (the live block says its scene, room and entrance), that the frames go on (60 of the
game's: no crash, no hang), that Link stands on a floor near the spawn he came in at and never fell out of the room on
the way there (the game puts him back, and all looks well after), and that the actors' heap keeps the kit's margin (its
largest free block at least `tools/mod_memory.py`'s `MARGIN`, looked at every 20 frames there).
With `--fights`, every boss and creature of the maker's in the room is fought as well: its body drawn, its attacks dealt
for 1500 frames with Link put near it and then further off, and then beaten.
It prints one line a room, in words, and exits 1 if any failed:

    == core
      hall/entry: ok: arrived (scene 0x71, room 0), ran 60 frames, Link on the floor at (0, 0, 571), the actors' heap's
      largest free block at least 1627 KB (the margin 64 KB)
      hall/inner: ok: ... (a spawn added for the test)

`python3 -m makerkit smoke` (`testplay.smoke_plan`) writes each project's **smoke builds** into
`maker/out/smoke/NAME/`: a spawn added to each room that has none (as a test build adds one), in as few test builds as
the scenes' 32 spawns allow (one, for every sample: a scene with more rooms without a spawn than it has spawns left has
them over further builds), each booting into its first room (`build-N.z64`, from your ROM: never share it), with the
project as written (`build-N.json`) and the plan (`plan.json`). A room that can't have a spawn (a scene whose 32 are
taken, none in it; no free floor) is said "not checked", with why. Each build is played on the route `maker_smoke`
(`runtime/tools/playtest/route_parts/maker_smoke.py`), a step a room, "smoke: SCENE/ROOM": booted straight into its
first room, then the game's own scene change (a door's transition, `Game.warp`) to each room's spawn: one boot a build,
which is quicker than a boot a room and as sound (each room is entered as the game enters it). Its numbers are in
`run-N/playtest.json` and `.md` beside the build, as the play test's. The seven samples' 28 rooms take about half a minute.

## The parts

Each part's kinds of thing, its records and its sample project.

### The game's models

Every model Majora's Mask has, placed as a thing or worn by a person: 13 groups of whole ones (people, enemies, animals,
items, masks, furniture, trees, doors, machines, buildings, lights...) and the loose pieces they're made of. The list is
the manifest's `"models"`, written by `runtime/parts/models.py` from the decomp as the runtime is built, its names from
`runtime/model_names.txt` (a better name is a line there, then a build): names, addresses and sizes only, never a byte of
the ROM. Left out: nine glow effects whose skeletons only their own actor can draw.

- **On a thing**, `"model": "cow/gCowSkel"` (`makerkit/parts/things.py` and `models.py`, whose notes have every key): its
  size, stretch and lean, how high it's raised, its shadow; its look (`"model_look"`: one of its animations, its speed,
  over and over, once or held at a frame, each eye and mouth it can wear, the colours its own actor gives it, a colour
  washed over all of it); how it moves (still, spin, bob, circle, float, slide, lift, rock, turning to face Link,
  or going along a path, and what a flag does to it: "Things that move");
  solid or not (a post Link's kept off, or its box, which he stands on and rides); what touching and striking it does
  (it breaks after so many hits and leaves something, or sets a flag). A model whose middle is its origin is stood on
  the floor by its box.
- **On a person**, the same `model` and `model_look` in place of one of the eight looks, with `"talk"`, an animation
  for while they talk, and `"turns": false` for one who doesn't turn to Link: the talk, the hours and the shop are a
  person's as ever.
- **In the game** it's drawn by `runtime/src/kit/maker_model.inc.c` from a record of `MOD_MAKER_TABLE_MODELS`, its object
  put in the room's object list: each different object takes some of the room's space (the meter), however many stand in
  it, so a room holds about six to ten different big ones.
  It begins as the game's own draw does: after the same setup list (its line's `"setup"`, `Gfx_SetupDL`'s number, where it
  isn't the usual 25), each of its lists in the solid or the see-through buffer (`"see"`), and the pictures and colours a
  limb is given as it's drawn (`"faces"`, `"paints"`, `"limb"`, one of another file's with it by `"with"`): a dust cloud is
  a cloud, not a black square, and a face has its own eyes. A setup past the game's own (128 on, `gfxread.SETUPS` and
  `maker_model.inc.c`'s `sMakerModelCombiners`, in one order) is an actor's own material: a Freezard's ice, a Biri's core.
  A colour of both kinds has its light and, after it, the shade the game has with it (a flame's yellow and red); one a
  person picks has a shade half as bright. The shade's `"alpha"`, where it isn't 255, is what cuts a splash or a flame out
  of its square. An item's lists come in the order its `GetItem_Draw...` draws them.
- **What the lists can't say** is a line of `runtime/model_names.txt` (its head says how each reads): a better name, the
  size (`scale`) or colours (`tone`) an actor gives in a way the reader can't follow, the pictures of a face, several
  lists as one model. A line naming what no model has stops the build.
- **In the editor** it's read from the maker's own ROM (`makerkit/models.py`, `gfxread.py`: the display lists walked, the
  materials' colours worked out, the textures decoded) and drawn as the game draws it, in the picker, on the plan and in
  the 3D view (web/editor/README.md, "The game's models").
- **The enemies that fight** are the puzzles part's (`ENEMIES`): 45, each with its kinds, on land and in water. The ones
  whose actors only work in their own room of the game (the Wizrobe, the Eyegore, the pirates, Gomess, the Gekkos and
  the aliens) are models here, and most of them bodies of the maker's own creatures and bosses, with fights of the
  maker's ("Bodies and attack cards").

The sample, `projects/models.json`, is a little ranch with a rancher to talk to, a horse that watches Link, a dog running
in rings, barrels that break, a platform to ride up to a heart, a moon over it and a wolf by night. Tests:
`tests/test_game_models.py`, and the smoke test's room.

### Ocarina of Time's models

The same picker, things and people, with Ocarina of Time's 1,363 models beside Majora's Mask's, for a maker who chooses
their own ROM of it too (US 1.0). An id of its is `"oot:sa/gSariaSkel"`; the rest of a thing or a person is as above.

- **The list** is `makerkit/oot_models.json`: names, addresses and sizes only, written by hand from the public decomp and
  a ROM with `maker/oot/make_models.py` (its notes say how; its names are `maker/oot/model_names.txt`'s) and committed,
  so no build needs either. `makerkit/oot.py` reads its models from the maker's ROM, as `models.py` reads Majora's.
- **In a build** (`makerkit/ootpack.py`), each different model is an object of the project's own (`OBJECT_MAKER_0` on,
  48 at most): what its lists, skeleton, and the animations and faces the project asks for reach, packed out of its file
  by the kit's packer (`tools/romio/pack.py`). His Links move by Majora's Mask's own animations, which have the same
  names. A project with one needs the maker's Ocarina ROM to be checked and built (`--oot ROM`; the app's `api.check`
  and `api.build` have an `oot`): without it, it's the error `oot-none`.
- **What's shared has none of it.** The patch has a hole of zeros for each object and the kit's fill table: numbers that
  say which bytes of the player's own Ocarina ROM go where, and the sha1 of what comes out (docs/how-it-works.md,
  "Pieces of other games: the fill"). A build for the maker's own play is filled from their ROM there and then
  (`makerkit.filled`); the player's page fills it from the player's (`web/play/fill.js`), and so does the kit's patcher.
- **In the game**, `z_mod_maker.c` gives an object its place in the object table only if its hole is marked filled.
  Where it isn't, `maker_model.inc.c` draws a violet crystal in the model's place, and whoever it is still stands
  there, talks and does all they did: a dungeon made with Ocarina's models can be played by someone without that game.

A model whose actor gives its lists matrices as it draws (grown Zelda's hair, the Bunny Hood's ears, a Like Like's
rings), of either game, has them in its line's `"moves"` (`runtime/parts/models.py`'s `MOVES`): where each is when
nothing moves. Tests: `tests/test_oot.py`, all of it with `MOD_OOT_ROM=YOUR_OOT_ROM.z64`, which `test.sh` and `smoke.sh`
take too: they play the built game filled in, or with crystals without it.

### The games' floors and walls

A room's floor, walls or ceiling can be one of the games' own: `"texture": "mm:woodfall_temple/wall_3"` or
`"oot:forest_temple/wall_3"` in a look, where one of the maker's own textures' names goes ("Rooms on a grid"). With no
colour it's as its game has it; a colour tints it.

- **The lists** are `makerkit/mm_textures.json` (600, from Majora's Mask's temples, towns, caves and fields) and
  `makerkit/oot_textures.json` (384, from Ocarina of Time's dungeons): where each is in its ROM, its format, its size, how
  many units across one is laid, and its mean colour, nothing else of what it looks like. `maker/make_textures.py --mm
  ROM --oot ROM` makes both from the places' own walls and floors (`makerkit/skins.py` reads what each face is drawn
  with) and they're committed; a name once given is kept, so an old project's looks stay as they were.
- **In the editor** a picture is read from the maker's own ROM (`preview.games`: `game_textures.picture`); the picker has
  them by game and by place, beside the others of the same place.
- **In a build** each is a hole in its scene's file, filled as a model of Ocarina's is, from the player's own ROM: a
  patch has none of either game's. The hole is the texture and the commands that load it, so where it's never filled
  those are no-ops and the face shows the texture loaded before them: one of the maker's own (`STANDINS`), in the real
  one's mean colour (`scenekit`'s `Filled`). A project with some needs the ROM they're from as it's built (`--mm`,
  `--oot`).
- **The temples** (`makerkit/temple.py`) have their rooms' own: each room is given the walls and floors most of it is
  drawn with in its game.

### Ocarina of Time's creatures

A room's enemy or boss may be one of Ocarina of Time's by that game's own code: `{"kind": "enemy", "enemy":
"oot_stalfos", "variant": "normal", "cell": [4, 4]}`, forty-nine of them beside Majora's Mask's forty-five, and its ten
bosses ("The game's own fights"). Each does what it does there: how it sees Link, what it does then, what hurts it and
what it drops. An actor's code is an overlay, a file of the ROM; both games come of one engine, so Majora's Mask can run
one of Ocarina's as an actor of its own once the numbers in it that differ are its own: where a field of a structure is,
the function a call goes to, an actor's or an object's number.

- **The list** is `makerkit/oot_actors.json`: for each of 82 overlays (a boss brings its pieces and what it throws), the
  places in its code that hold such a number and, by name, what goes there. Places, numbers and names only, nothing of the
  ROM's. `maker/oot/make_actors.py` writes it by hand from the public decomp: it compiles a creature's source once more
  against headers with Majora's Mask's structures and constants (`oot/actor_shim.py`; which, `oot/actor_names.py`) and
  refuses whatever comes out different from the ROM's in anything but numbers. It's committed, so no build needs the
  decomp. **Run it again** when a structure it names moves in the runtime, or a line is added to
  `mod_maker_ocarina_calls.def` (its notes say how).
- **In makerkit** (`oot_actors.py`): which one an enemy's name and variant are (`ENEMIES`), what it brings in besides
  itself (`needed`), and what a room has to say to it: one that lives in water (`SWIMS`, else the warning `no-water`),
  that goes along a path of the project's (`PATHS`: two of the Bubbles), that hangs on a wall (`temple.ON_WALLS`), that
  waits for another (`WAITS_FOR`: the Dead Hand stays in the ground till a hand of its has hold of Link: `no-hands`). What
  its bosses and Navi say there are words of the maker's (`TEXTS`), in the project's texts.
- **In a build**, the project's creatures are one file of zeros, a hole, and each object of theirs another. The kit's fill
  table says how whoever has both games makes them from their own Ocarina ROM: a copy of the file with those numbers
  changed (`tools/fillkit.py`'s `edit_words`, which never changes more than a third of a piece's words). So what's shared
  has nothing of that game, as with its models. A project may have 40 of its actors, pieces and all (`oot-many`).
- **In the game** (`runtime/parts/ocarina.py`), `z_mod_maker_ocarina.c` gives each its row of the actor table
  (`ACTOR_MAKER_OCARINA_0` on) once its hole is marked filled. Before the first of them in a scene comes their host
  (`En_Maker_Ocarina`), an overlay in memory only where one of them is: the functions of Ocarina's that Majora's Mask
  hasn't, or does otherwise, written anew (`z_en_maker_ocarina_calls.inc.c`), and how a blow of Link's lands on one of
  them, by that game's rules (its damage table is read from the player's ROM). A weapon of Majora's Mask's counts as
  the one it's most like there. For someone without an Ocarina ROM there's no such creature: a room that waits for them
  to be beaten is cleared at once, and a boss's reward is there without its fight.

Not in the list: Dark Link and the Big Octo (their code is their rooms' too), Hintnuts and Shopnuts, and the Gold
Skulltulas, which are the maker's own creature with that body.

`tests/test_fights.py`, `test_temples.py` and `test_game_models.py` have each where it's put, and every one was played in
the emulator: met, struck and beaten.

### Ocarina of Time's music

A song's name can be one of Ocarina of Time's (`"oot:forest_temple"`) wherever a song of the game's can be named: a
scene's, a boss's, a cutscene's. The list and where each is are `makerkit/oot_songs.py`'s, whose notes say which aren't
there and why.

- **In a build**, a project's songs are one file: their sequences, their soundfonts, and each sample once, all a hole of
  the fill. A project may have twelve songs on seven soundfonts (`MOD_MAKER_SONGS`, `MOD_MAKER_FONTS`); past either it's
  an error that says so.
- **In the game**, the runtime has that many lines at the end of the game's sequence table and rows at the end of its
  soundfont table (`runtime/parts/music.py`; the kit's `src/mod_font_slots.h`), and as the ROM starts
  `ModMaker_ReadSongs` gives each its place. Where the hole isn't filled, a line plays the song of Majora's Mask's its
  record names instead (`SONGS`' last column).

### Puzzles and dungeons

Dungeon logic on flags, and the game's own puzzle pieces and enemies by name. The runtime's half is
`runtime/parts/puzzles.py` (the event's actor, `En_Maker_Event`, started by `new-actor --kind event`, its code in
`runtime/src/overlays/actors/ovl_En_Maker_Event/`); makerkit's is `makerkit/parts/puzzles.py`, whose notes have every
key.

- **The event** (`{"kind": "event"}`, a record of `MOD_MAKER_TABLE_EVENTS`): unseen where it stands, it waits on what
  its record asks, held for a time, then does it. Its WHEN: up to four flags (all of them, or any one), a room's
  enemies all beaten (the game's own clear), no foe left of one part of a room (`"beaten"`: none in that box, and none
  that was put in it gone after Link), Link inside a box, any of them together, and how long that's held in a
  row. Its THEN: a flag set or cleared, the solved chime, and if asked a short look at a spot (its cutscene waits on
  the side gate, `ModEvent_CanStartCutscene`, and shows through the boss kit's camera), or else one of the project's
  cutscenes (`"cutscene": its name`, "Cutscenes"). Once, or every time its
  condition comes to hold again. Its saved state is the flag it sets: a once event is done whenever its flag is set.
  Everything it does runs from its update, so a time stop holds it.
- **The game's pieces**, each the game's own actor with its params built from its fields and its object put in the
  room's object list (every number from the runtime's manifest, read from the game's headers): a floor switch
  (`Obj_Switch`: once, toggled or held down, small or big), its crystal (`"type": "crystal"`, set by anything that strikes
  it) and its eye (`"type": "eye"`, by an arrow; hung on a wall with `"on": "wall"`), either once or toggled; a chest
  (`En_Box`: what it holds by its get-item name,
  `GI_RUPEE_PURPLE`, any item the game gives, or its ice trap, which freezes Link and gives nothing; its chest flag, small
  or big, there from the start or appearing on a switch flag or on the room's
  clear, or falling in as it appears; one that holds one of the project's items by its id or name is the runtime's chest
  of it, `En_Maker_Item`'s, with the same keys: "Items", "How Link gets one"); a pot (`Obj_Tsubo`); a crate
  (`Obj_Kibako` small, breaking to the sword; `Obj_Kibako2` big, only to a bomb, a powder keg or a Goron's punch); a
  torch (`Obj_Syokudai`: lit, unlit, lit while a switch flag is set, or setting one once Link lights it, with a burning
  Deku Stick or a fire arrow); a push block (`Obj_Oshihiki`: gone on a switch flag or appearing on one; grabbed and
  pushed 60 a time, a small one in any form, a medium or large one only with a Zora's or a Goron's strength); a pickup
  (`En_Item00`). A pot's, crate's and pickup's flag is a collectible flag: once taken, its drop is gone for the cycle.
  The floor switch, the push block and the pot need the dungeon keep: their scene's kind is `"dungeon"`. A chest holds
  none of the game's maps and compasses, which the game ties to its own dungeons.
- **Small keys and locked doors**, the game's own: a chest's `GI_KEY_SMALL` or a pickup's `small_key`, and a door
  locked by one (`"lock": {"key": n}` on a shutter, `Door_Shutter`'s key-locked kind, or on a knob door, `En_Door`'s
  `ENDOOR_TYPE_LOCKED`: drawn with its chains and lock, it takes one key, and switch flag `n` keeps it open from then
  on, for the cycle). Each project scene counts its own: a key from one opens doors of that one. The boss key comes
  with them as cheaply: a chest's `GI_KEY_BOSS` (`"size": "ornate"`, the game's boss key chest, if it likes) opens the
  scene's boss door (`{"kind": "boss", "lock": {"key": n}}`, `Door_Shutter`'s), which keeps it. Its object heads both
  its rooms' object lists (the kit's `WAY_OBJECTS`): a room change keeps only the head of the old room's list that the
  new one's matches, and a boss door whose object went would go with it, never shutting behind Link, and only its
  shutting finishes the room change (a boss behind it would never begin its fight). Keys are put only in rooms of the
  project's own scenes.
  How: the save keeps a small key count (and the boss key) for nine dungeon indices, and `gSaveContext.mapIndex` says
  which one the game's chests, pickups and doors use. The game's temples count on 0 to 3; 4 (the inverted Stone Tower
  Temple's) is never counted on, as the game folds that temple into 3; 5 to 8 are the boss lairs', where nothing
  gives, spends or shows a key. So the maker's scene n counts on index 4 + n: the code segment's module `maker_keys`
  (`runtime/src/code/z_mod_maker_keys.c`, `mod_maker_keys.h`) points `mapIndex` at it as the scene is entered, before
  its actors, and the game's own pieces do the rest; the game's own keys are never touched, and the Song of Time zeroes
  the four indices with the game's (and takes the boss keys), as it closes the scene's chests and doors again. That,
  not a count of the maker's own in the save, because every piece that gives, spends or locks by a key is the game's
  own and reads `mapIndex`: a count of the maker's would have needed hooks in `Item_Give`, `Door_Shutter` and
  `En_Door`. The game draws its key counter only in its temples: in a maker scene with a door locked by a key, the
  module asks for it from its `drawHud` row as the kit's HUD icon and number (`ModHud_Icon`, added to the kit with this
  part, and `ModHud_Number`), where and as the game draws it, once a key has been had there (its count 0 or more, the
  game's rule).
- **Enemies** by name: keese (normal, perched, fire, ice), chuchu (blue, green, yellow, red), deku baba (normal, big),
  mini baba, skulltula, guay. A room's clear (a shutter's `"lock": "clear"`, a chest or event waiting on it) comes as
  its last enemy goes; makerkit warns of a room that waits on its clear with none.
- **An entry's say.** `En_Box` reads its switch flag from its entry's z rotation: the chest's kind returns
  `{"plain": {"z": n}}`, and the core writes that rotation as the plain number (`scenekit.Place`'s `raw`, the game's
  `0x2000` flag on the entry's actor id). An item past the seven bits a chest's params have for one (the masks from
  Keaton's on, the deeds) has its eighth in the x rotation the same way, which the runtime's `En_Box` reads
  (`ENBOX_ITEM_HIGH`, `runtime/parts/puzzles.py`) and no chest of the game's has.

The event's record, `ModMakerEventRec` (0x40 bytes, its size in the manifest; the actor reads it once, at its Init,
and refuses one out of range by not being there):

| Offset | Field | |
|---|---|---|
| 0x00 | `when`, `flagCount`, `any`, `every` | what it asks (`EN_MAKER_EVENT_WHEN_*`), its flags, any one, every time |
| 0x04 | `flags[4]` | `ModMakerFlag`s |
| 0x14 | `boxMin`, `boxMax` | Link's box (`Vec3s`) |
| 0x20 | `room`, `act`, `after` | the room whose clear, set or clear (`EN_MAKER_EVENT_ACT_*`), the frames held first |
| 0x24 | `target` | the flag it sets or clears |
| 0x28 | `chime`, `look`, `lookFrames`, `lookAt` | the chime, a look, its length (30 to 400 frames) and its spot |
| 0x32 | `cutscene` | the project's cutscene played as it happens, its record's index + 1 (0: none) |
| 0x34 | `foesMin`, `foesMax` | the box whose foes are to be beaten (`Vec3s`) |

The sample, `projects/puzzles.json` (what moves has its own: "Things that move"), is a keep of seven rooms behind a door
in South Clock Town: a hall of pots,
crates, torches and a pickup; an arena of six enemies whose shutter into the next room is locked to its clear, a chest
that appears at the clear and an event that sets a project flag then; a room of floor switches where an event needs two
of them to set the switch flag that a chest appears on and a torch lights by (with its look at the chest), and a third
opens a switch-locked shutter; a vault with a big chest, a push block, a spot that sets a project flag once Link has
stood in it a second (and a thing that flag shows) and a small key for its shutter locked by a key; a key hall whose
torch, lit by fire, sets the switch flag a chest falls in on, holding the key to its locked knob door; an events room
whose two held floor switches light a lamp (a project flag's thing) each time either is pressed (`"any"`, `"every"`),
a spot whose event puts it out (`"clear"`), and the boss key's chest; and the boss door into the last room, with an
exit pad back out.

Its route, `maker_puzzles`, plays all of it and reads each answer from the game's own state: the hall's pieces where
makerkit put them with their params as written (a torch lit, one not); the pickup taken (its collectible flag); a pot
and a small crate broken by Link's sword and their drops taken (their collectible flags, the rupees); the arena's
shutter never offered while its enemies stand; the arena cleared (its enemies killed by the harness: the step's point
is the shutter, the chest and the event that wait for the clear, not the fight), its shutter open, its chest there and
its event's flag set once; the switches' event not happening on one switch, then its look, its flag set inside it,
the chest appearing and the torch lit; both chests opened (the rupees, the heart piece's chest flag); the switch-locked
shutter opened by its switch; the spot's event no sooner than its second; the block pushed west twice by Link,
resting where its record's spot and two of the game's pushes (60 each) put it; the shutter locked by a key never
offered with none (the counter not shown, the scene's count -1), the key taken (its count 1 on the scene's own dungeon
index, `mapIndex` pointed at it, the counter showing 1), the shutter opened by it (the key spent, its switch flag set,
the counter 0) and offered again with no key left (it stays open); the knob door locked while Link has no key; a Deku
Stick (given by the harness, on C-Left) lit at the lit torch and put to the unlit one, which sets its switch flag; the
chest falling in on it from up in the air to the floor, opened for the next key; the knob door opened by it; either
held switch setting the lamp's flag, every time it's pressed (the event twice), and the spot clearing it in between;
the boss door never offered without the boss key, the ornate chest's boss key, and the boss door opened by it (its flag
set, the boss key kept); and the exit pad out to the town. Not played yet: a block gone or appearing on a switch flag,
a medium or large block (a Zora's or a Goron's strength), a floor switch that toggles, a big crate broken (a bomb, a
powder keg or a Goron's punch), and a torch lit by the items part's fire (the route's fire is a Deku Stick).

### Things that move

A gate, a bridge, a platform, a floor that sinks: each is the general thing ("The game's models") in one of the games'
bodies, with one of two say in its record. The editor has the common ones ready made (web/editor/README.md, "Simple mode:
the parts that move").

- **A flag moves it.** `"moves_on": FLAG` (a switch flag, a project's), and `"moves"`: `"up"`, `"down"`, `"aside"` (its
  left) or `"ahead"`, by its own size that way or by `"moves_by"`; `"away"`, it isn't there; or `"starts"`, its motion,
  still until then. It goes back as the flag's cleared. Its speed and sounds are the game's own bars' (up slower than
  down), its collision goes with it, and one whose flag is set as Link comes in is there already.
- **Along a path.** `"motion": "path"` and `"path"`, one to thirty-one points, each a cell or a spot: from its place to
  each and back the way it came, or `"round": true`, on to its place from the last, at `"speed"` tenths of a unit a frame
  (40 unless it says). A solid box carries Link. The points are one of the scene's paths, the game's own list (at most 64
  a scene, two that are the same one), which a creature's beat uses too ("Creatures").
- **On a wall.** Anything put by its cell may say `"on": "wall"`: its back to a side of the cell with a wall (the side
  its yaw says, or the first with one), at a height that suits it or at `"raise"`: a switch's eye, a torch, a sign, a
  creature that waits up there. No wall there is an error at the part (`wall-none`).

The sample, `projects/moves.json`, is three rooms of a works: a hall cut in two by a gate a crystal raises, with an eye
that starts a platform over a pit and an ice trap in a chest; a yard whose gate sinks once the foes of its far corner are
beaten, before a chest with a mask past the seven bits; and a guard's walk. Its route, `maker_moves`, plays it as a test
build into the hall: the shut gate keeping Link out, the crystal struck by his sword and the gate up (as high as itself)
with Link through it, struck again and shut; the platform still until an arrow shuts the eye, then carrying him over the
pit; the ice taking his health and giving nothing; the corner's chuchu gone (the harness's doing: the step's point is
the rule) and the gate down with the other still about; the mask his; the guard at both ends of his beat, then seeing
him, and Link back at the spawn he came in by, and left alone there. `tests/test_moves.py` holds every key and every
mistake to its own place in the project.

### The game's own things

`{"kind": "prop", "prop": NAME, ...}`: the things the game's dungeons, woods and towns are made of, by name, each the
game's own actor with its logic, its model and its sounds, its params built from plain fields. `makerkit/parts/props.py`
is one table of them, `PROPS`: a row a thing, with the fields it has and no others (one it hasn't is an error at the
field); `python3 -m makerkit schema` writes the same table into `schema/props.schema.json` (`"props"`), which the editor
builds its palette and its bubbles from. What there is:

- **To stand on and climb**: a Deku lift, a wooden lift, a lift with a Deku flower on it, a flying bean plant, a tower's
  great block, a boat and an ice floe (each along a path), a platform that falls and one that rises under Link, a lily
  pad, arms that turn with flowers or spikes, a jet of water, a platform only the Lens shows, a ladder; a hookshot post
  and target, a stump, a Deku flower.
- **Traps**: a boulder (stone, wood or snow), a spiked log and post, a blade trap, a mine that rolls, hangs or floats on
  its chain, flames that leap up, a ring of fire, a pot that flies, an eye that breathes fire, icicles, a bumper, a
  whirlpool, rocks that fall, a wind.
- **To break, burn or melt**: a barrel, a wooden panel, a beehive, a flowerpot, snowballs, an ice block, a rock, five
  boulders, a bomb flower, a sun block, webs, ivy.
- **To work**: a sun switch, a Goron's switch, a stone switch, a statue and stone blocks that are pushed, a block that
  slides on ice.
- **What grows and lives**: bushes, grass, trees, shrubs, a palm, flowers; a cucco and chicks, a dog, a cow, fish, bugs,
  butterflies, gulls.
- **Towns, treasure and the air**: Rupees in a ring, a row or a column, a flag, a milk can, a postbox, a clock,
  gravestones, a gong, a glow of any of nine colours, snow, sparkles, drips, smoke, the sounds of a place, a spring.

The fields: `variant`, `size`, `speed` and `colour`, the first of each what it is unless it says; `path` (as "Things that
move" has it: there and back, or `round`), with `wait` at its ends and a boulder that `breaks` at its own; what's in it
(`drop`, and the collectible `flag` that keeps it taken); the switch flags it `sets` as it's broken, burned, melted, worked
or pushed home, and the one that has it there (`appears_on`), gone (`gone_on`), going (`moves_on`) or still (`stops_on`);
how many squares a statue is pushed (`cells`), how many links a mine's `chain` has. What it needs round it is said where
it's missing: water, the dungeon keep (a scene whose kind is `"dungeon"`) or the field keep (an outdoor scene), a wall.
How high it is comes from its row (what hangs is at the room's ceiling, what floats at its water's top, a lift as high as
it is deep) unless `raise` says. A path of its actor's is one of the first so many of the scene's (a boat's 31, a lift's
127): past them it's an error at the path. The game's ladder shows itself only once its switch flag is set: one with no
`appears_on` is there from the start, on the last of the flags 63 to 1 that nothing in its scene names
(`puzzles.flag_from_start`), which the scene's record carries (`ModMakerScene.on`) and the runtime sets as Link comes in,
before the scene's actors are made.

A row's params, its rotations read as plain numbers and its paths' numbers are what its actor reads (the decomp's
`z_*.c`): each was put in a room of its own in every kind, size and colour, played in the emulator and looked at.
`props_zoo.py` writes those rooms as projects, for the smoke test after a row is changed or added:

    python3 maker/props_zoo.py DIR && maker/smoke.sh DIR/*.json

### People

Two kinds, `person` and `sign`, both `En_Maker_Person` (a sign is its signpost look): its record a
`ModMakerPersonRec` of `MOD_MAKER_TABLE_PEOPLE`, its talk's nodes `ModMakerTalkRec`s of `_TALKS`, its hours
`ModMakerHoursRec`s of `_HOURS` and its shop's items `ModMakerShopRec`s of `_SHOPS`, all in
`runtime/src/overlays/actors/ovl_En_Maker_Person/z_en_maker_person.h`. The project's keys are in
`makerkit/parts/people.py`'s notes.

- **Looks.** The game's own people, each by its object and its skeleton's symbols: `man` (a carpenter, `OBJECT_DAIKU`),
  `woman` (Anju's mother, `OBJECT_AH`), `child` (Romani, `OBJECT_MA1`), `old_woman` (the Bomb Shop's lady,
  `OBJECT_BBA`), `goron` (`OBJECT_OF1D_MAP`), `zora` (`OBJECT_ZO`), `deku` (a business scrub, `OBJECT_DNT`) and `scholar`
  (the marine researcher, `OBJECT_MK`); a sign is the game's signpost (`OBJECT_KANBAN`). makerkit puts the look's
  object in the room's object list; the actor asks for it again at Init and is killed if there's no room for it.
- **What they do.** A person stands as their look does in the game, or has an `act`: a move over and over, its keys a pose
  clip's ("Cutscenes": every joint's bends, how high it has them, their spins and flips), eased from one to the next and
  round again. The keys are records of `_POSE_KEYS`, one copy however many people do it; the actor holds two of them at a
  time (`EnMakerPerson_Act`) and lays the stance over its idle with the pose layer. It fades out as they talk or walk
  their hours' path, and in again after. The editor's picker writes one of the ready moves (`cutscenes/moves.js`'s
  `actOf`), and its 3D view lays it over the model's own animation as the runtime does (`makerkit/acts.py`; each look's
  limbs for the joints are the manifest's `EN_MAKER_PERSON_RIG_*`, read from the actor's own table). A person who's one of
  the game's models plays that model's animations instead.
- **Talking.** While a talk is on, each look plays its talking animation, the game's own for its skeleton by symbol
  (`EN_MAKER_PERSON_TALK_*` in the actor's header: the carpenter's stance as Mutoh's men talk, Anju's mother's talking
  loop, Romani looking about, the bomb shop lady's sway, a Goron's hand tapping, a Zora's hand bob, a business scrub's
  bob, the researcher stroking his chin), blended in and back to its idle after. Its head turns toward Link when he's
  near and while it talks, the game's way: the game's own tracking (`Actor_TrackPlayer`, `Actor_TrackNone`) put onto
  its look's head limb as its vanilla actor's limb callback puts it (the limb, and the limb's axes for the yaw and the
  pitch), added as the limb's drawn (the skeleton kit's turns, `ModSkel_Turns`). A business scrub has no head to turn,
  a sign never turns. Its cost, measured: 992 bytes of the overlay (912 of code, with the skeleton kit's turns, and
  80 of its looks' table); with the project's items in its talks and shops (528 more) the overlay went from 19280
  bytes to 20800; with any of the game's models as a look, 27792, its budget 30720.
- **Talks.** A list of nodes, made at Init into the kit's `ModTalk` lines: a box (`say`), a question of two or three
  choices (`ask`), a flag's branch (`if`), an item given (`give`: one of the game's by its `GI_` name, held up with its
  fanfare, or one of the project's own items by its id or name, held up by the give kit with the item's `about` for its
  box, given as it's held up, before Link is let go), rupees taken (`pay`), and the runtime's own steps, done as the
  talk passes them: rupees given, health given, a flag set or cleared. A talk the project names in its `"talks"` is
  written once and shared.
- **Hours.** Stretches of the clock on some of the three days, each with its spot or a walk of two to four points and
  maybe a flag, made into `ModSchedule` lines: away, a person isn't drawn and doesn't talk; walking, it's where the clock
  puts it on its way (an even pace, point to point).
- **Shops.** Up to `MODSHOP_STOCK_MAX` items on the kit's shop (`ModShop`), each the game's (by its `GI_` name) or one
  of the project's (by its id or name), with its price, its own three-choice box and maybe a flag that sells it once;
  the counter's boxes are the project's or the part's plain words. The stock stands on the counter (`ModShop_Draw`): a
  game item as its get-item model, its object and draw id the game's get-item table's (read by the runtime's people
  part into the manifest, `EN_MAKER_PERSON_GIVE_OBJECT_<GI>` and `_GID_<GI>`, which makerkit writes into its record;
  the shop kit asks for the object), one of the project's as its icon. The item registry draws two of the project's
  icons a frame outside the pause menu, for every caller together: a third in view is left off while two are drawn.
  One of the project's items Link has isn't sold to him again (the registry gives one of each), and it's held up with
  its `about` as its box when it's bought.

A bad record never crashes the game: a look out of range or a missing record kills the actor, a scale out of range is
1.0, a node that names a message outside the project's text or a node past the talk's end ends the talk there, an item
that's neither one of the game's nor a line of the item registry is left out, a shop with a box missing isn't a shop.

The sample, `projects/people.json`, plays on `maker_people`: its people as their records say (a person of the day here
in the morning, one of the night away), a person walking the points of its hours (where the clock puts it on its way,
and on along it as the clock goes), a choice that gives 20 rupees and sets a flag, the same person talked to again
saying the line the flag picks, a talk's animation (the skeleton's animation the look's talking one while its box is
up, its idle after; read in every talk the route has with a person: the carpenter's, Anju's mother's, Romani's and the
Goron's), a signpost read, one of the project's items given in a talk (held up, its box the item's, his
afterward: the item registry's pouch flag), the shop's counter showing its stock (the piece of heart's get-item
model's object in, the project's tea's icon among the registry's), a piece of heart bought at the shop, the project's
tea bought there (his afterward), and the square at night with the night person there and the day person gone.

Not yet: a walking animation for a person on its way (it keeps its idle as it walks); the talking animation read on
the route for the looks it doesn't talk to (the bomb shop lady's, the Zora's, the scrub's and the researcher's); a
head's turn seen the
right way round on every look (the axes are each vanilla actor's, read from its limb callback; Anju's mother's and the
Goron's actors turn the head in the world's axes, and theirs here are Romani's); a sword on the counter (its model is
the blade registry's to name, so a sword stands on none); and the counter's draw itself read on the route (its model's
object and its icon are; its display list isn't).

### Bodies and attack cards

What the boss and the creatures share is the maker's fighting kit (`runtime/src/kit/maker_fight.inc.c`, its records in
`runtime/src/mod_maker_fight.h`), an overlay kit each of the two actors includes; makerkit's side is
`makerkit/parts/fight.py`, whose notes give every key.

- A body (`MOD_MAKER_TABLE_BODIES`, `ModMakerBodyRec`) is any model of either game's ("The game's models") with an
  animation for each of ten things it does (standing, walking, a tell, a blow, a leap, a roar, hurt, down, dying,
  resting: one it hasn't is its standing one), its size to a blow, how high it floats and whether it dips down in its
  openings, up to two models beside it (hands, drones) and one that follows it many times over (a serpent's body), and
  its four sounds. Link's own animations work on any body with his skeleton (Dark Link).
- The ready-made ones are `makerkit/fighters.py`: Ocarina of Time's bosses, small bosses and enemies, and Majora's
  Mask's own, each with its animations, its sounds, what hurts it, and what it's like as the maker's boss or creature.
  They're the maker's own fights with the games' bodies, told in cards, not the games' own fights. A project may start
  from one (`"like"`) and change anything. The bodies the maker had before keep their sizes, by their `"size"`.
- What hurts it (`"tough"`): any blow, only a blow in its openings, only once it's knocked down (which needs a weapon
  that does it: `"stuns"`), or not from the front (a shield); and, if it says, only by some weapons. A blow that does
  nothing clangs.
- A card (`MOD_MAKER_TABLE_CARDS`, `ModMakerCardRec`) is a tell, a blow and an opening, of fourteen kinds: charge, slam
  (a leap and a shockwave), volley (shots in a stream, a fan or a ring), summon (game enemies, or creatures of the
  maker's), grab (the kit's `ModBossGrab`: held, then thrown or crushed, unless he struggles free), swipe, spin, beam,
  breath, rain, burrow, orbs (balls that follow him, struck back with a blade, and back again), vanish and rest. Each
  has its numbers in its kind's range (`LIMITS`, clamped again in the runtime), what it's made of (`"element"`: fire
  burns, shock sparks), how near or far Link must be for it, and animations of its own if it wants them.

### The boss

`Boss_Maker` (`runtime/src/overlays/actors/ovl_Boss_Maker/`), a boss fought in a room on the kit's boss kit (the
room boss's template), its attacks a deck of cards. A room's `{"kind": "boss", ...}` gives its look, its size, its
health (in blows), its title (a message of the project's), its theme (an `NA_BGM_` name), its phases, what its fight
refuses and its reward; the keys are `makerkit/parts/boss.py`'s notes. It's a record of `MOD_MAKER_TABLE_BOSSES`
(`ModMakerBossRec`), its phases' cards records of `MOD_MAKER_TABLE_CARDS` (`ModMakerCardRec`), both in the actor's own
header with their sizes asserted and in the manifest; the actor reads them once at its Init and clamps every number to
its kind's range (a card it can't play, a summon of no actor, is left out; a boss with no card isn't spawned).

- Its phases: one to four, each from a share of its health on, each dealing one to six cards in turn (as listed) or at
  random, with a pause between and its walk's speed. A phase dealt at random is a shuffled deck (the kit's
  `MODBOSS_ATK_DECK`) in which each card is as many times as its weight (`"weight"`, a card's own or a phase's
  `{"card": "rush", "weight": 2}`; 1 by default; a deck's weights add up to at most `BOSS_MAKER_DECK_MAX`, 12): the
  whole deck dealt before any of it again, so a card comes up exactly as often as its weight says. A phase dealt in
  turn deals each card once, in its order, whatever its weight.
- Its body and its cards, named in the project's `"cards"` or written in place, are "Bodies and attack cards"'s; a
  phase says how it goes between them too (`"move"`: after him, round him, keeping its distance, away, or not at all).
  `flame`, the kit's stand-in, is its body by default or while a body's object isn't in. What a body costs is its
  objects in the room's object space, which the meter counts.
- Its fight's rules: `"refuse"`, from a fixed menu (`heal`, `magic`, `masks`, `explosives`), is the kit's fight rules'
  `refuse` (`MOD_CAN_*` bits, the one addition to the kit's rules this part needed: docs/boss-kit.md, "The rules every
  boss keeps"), set as its fight begins and gone when it ends: every ability line that can do one of them is refused
  in its fight, the game's potions and the project's items alike (an item that heals is `MOD_CAN_HEAL` on its line),
  greyed on its C button.
- Its fight keeps the boss kit's rules (docs/boss-kit.md, "The rules every boss keeps"): its walk-in seals the room and
  begins its intro, the clock held and a game over's continue where Link stood as it began, the songs working; a time
  stop freezes all of it (everything runs from its update); every blow on it is the kit's hurt and settle.
- Its title is the game's own title card of a message (the kit's `ModBoss_ShowTitleText`: a maker's title is the
  project's text, never a texture in the ROM).
- Its reward: its flag set when it's beaten (a project flag: what the project shows on it appears; kept, it stays
  beaten), the room cleared the game's way (a shutter locked to the clear opens), a heart container until its heart flag
  is set, and a blue warp if asked: `true` or `"back"` back where Link came into the scene, or where an exit's `"to"`
  says (a project scene's spawn, an entrance of the game's), the record's `warpTo`.

The editor's boss, creature and card views (`web/editor/src/boss/`) read their menus and ranges from the parts' app calls
`tables` (the ready-made bodies, each card kind's `LIMITS`, the deck's most, and a card's blow in frames as the fighting
kit times it, `BLOW_FRAMES`), never a copy of them.

The sample, `projects/boss.json`, is a keep whose hall has a shutter into an arena where Gekko deals three cards in turn
(a charge, a grab that throws, a volley), refuses heals in its fight, and from half its health deals a weighted deck of
four cards (its charge twice in it, a summon of two Keese among the rest); beaten, its blue warp takes Link to the
keep's second spawn. Its route, `maker_boss`, takes the door in South Clock Town, the shutter into the arena (the boss's
record as written, its look in), the walk-in (the arena sealed, its title the project's message, its theme, the clock
held over a second, no song refused, its continue point on the arena's floor), a first blow of Link's sword and its
first phase's cards in turn; its grab card holding Link for its whole hold and throwing him (his health down its damage
as he lands); its grab card again, and Link struggling free by the harness's mashing (A and B in turn, the stick turned
round) before its hold's end, with no throw; a red potion given by the harness on C-Left in its fight, greyed and doing
nothing when pressed; a game over mid-fight (the harness sets Link's health to 0): the game over's own way back, Link on
the fight's continue point, the continue choice, back into the fight, the fight begun again by the boss's waiting
state (its health whole again, the clock held, its theme, no song refused); its second phase at half its health and two
whole decks of it dealt, each card in each as often as its weight (the adds out); its defeat (its flag's thing shown,
its adds gone, the heart container out), the heart container taken (Link's hearts one more), the red potion working once
the fight's over, the shutter open again, and back in the arena its blue warp taking Link to where its record says (the
save's entrance the record's, Link at that spawn). Link's health is topped up by the harness while he fights (counted
in the step's notes; never while a step measures it), so a card's blow never ends the route.

Not played yet: a grab's crush, the looks besides Gekko on every build (the three added with the grab card were each
written into a copy of the sample and played on its whole route once, by hand, as they were added), a fight's `magic`,
`masks` and `explosives` refusals, a
project's own healing item refused (the items part's, by its line's `MOD_CAN_HEAL`), the continue choice's second
answer (back where Link came in), a blue warp `"back"` or to an entrance of the game's, and a time stop mid-grab (the
kit has none: a mod that adds one is held to "Time stop wins against all").

### The game's own fights

A boss may be one of the games', fought as its game has it: its own actor, with its logic, its cutscenes, its title,
its music and its health. In a room, `{"kind": "boss", "fight": "odolwa", "cell": [6, 6], "reward": {...}}`: only where
it is, what its fight refuses and its reward are the project's. There are twenty-two (`makerkit/fights.py`, a line each,
which says what each key of a line is). Majora's Mask's twelve:

- the big ones: Odolwa, Goht, Gyorg, Twinmold, Majora (his three forms, one after another) and Igos du Ikana with his
  two knights;
- the small ones: both Gekkos (on a Snapper, and in the Mad Jelly), the Wizrobe (of ice or fire, his stands where the
  project says: `"stands"`), Gomess, Wart and the pirate leader (one of three by her colours, `"variant"`; one who beats
  Link throws him out, where `"lost"` says).

And Ocarina of Time's ten, each by its own code ("Ocarina of Time's creatures"), for a maker with that ROM too: Gohma
(`"oot_gohma"`), King Dodongo, Barinade, Phantom Ganon, Volvagia, Morpha, Twinrova, Bongo Bongo, Ganondorf and Ganon.

Dinolfos, Iron Knuckles, Big Poes, Garo Masters, Eyegores and Takkuri are the game's own too, as enemies
("Puzzles and dungeons"), and so are Ocarina's Stalfos, Lizalfos, Dead Hand, Flare Dancer and the rest of its small ones.

**What it needs is asked for, or said.** A room has one of these and no other boss (`fight-alone`). makerkit puts what
it loads and what it's fought with (its helpers: Igos's light, the Wizrobe's stands) in its room's lists, and says
(warnings: it may still be fun) where the room is smaller, lower or of another shape than the fight was made for, where
Twinmold has no sky, and what Link can't win without when nothing in the project gives him it. The editor offers to
bring in the boss's own room, read from the maker's ROM (`kit.call("temple.own_room", fight)`: "The game's temples").

**A fight with places of its own.** Goht runs a ring round the middle of the world, Gyorg's platform stands there, and
Odolwa falls from over it: such a fight works at one place only (its line's `"at"`). Its maker puts it wherever they
like: the scene is written moved over until the boss stands where the game has it (`makerkit/moved.py`: every room, way,
thing, area, path, spawn and film of the scene with it), and nothing in the project says so. One to a scene
(`fight-places`).

**In the runtime** (`runtime/parts/fights.py`), a keeper nobody sees stands where the boss is put (`Boss_Maker_Game`,
its record `ModMakerGameFightRec`, a row of `MOD_MAKER_TABLE_FIGHTS`). It does what the game's own boss room did: it
brings the boss in with its helpers, its cutscenes and its scene's lights (read from that scene's file in the ROM, so
the project holds none of them), seals the room, holds the clock and sets the continue point as every boss fight does
("The boss"), sees how the fight ends (a heart container and a blue warp of the game's, whose places the project's take;
the boss gone; or Link sent to another scene, as Majora does, where he stays instead) and puts out what's won: the
flag, a heart container, a blue warp. While the fight is on, the scene *plays as* the game's own lair
(`ModHooks_PlaysAs`), so the Giant's Mask and the Fierce Deity's Mask can be worn there and Gyorg catches Link as he
does. A temple the save says is cleared has no say in a project (`ModHooks_InProject`). Twinmold's sandstorm and sky
are drawn only where the scene has them. The game's bosses are otherwise untouched: the vanilla lines this changes are
in the part, each with its reason.

The sample is `projects/fights.json`: a Wizrobe's hall with his stands placed by hand, then Odolwa's ring. Its route,
`maker_fights`, begins with exactly what the project gives Link; goes through the shutter into the hall, which seals,
the fight begun with the clock held and the scene's own music going on; a game over in it, and the choice to go back
into the fight; the Wizrobe beaten, his flag set, the hall cleared and its shutters open; then Odolwa's ring with his
lair's lights and his entrance, a game over and straight back in (Link came in where the fight begins, so there's
nothing to choose), his defeat, the heart container taken, and the blue warp to where the project says. The other fights
were each played in the emulator from the entrance to the reward, in their own dungeon (Majora's three forms, Goht round his
ring, Gyorg under water, Twinmold with the Giant's Mask), and Ocarina's ten from their entrances to their rewards.

In the editor each has a tile, a page and its own room at a click (`web/editor/README.md`, "The game's own fights").

`tests/test_fights.py` has each line against the runtime's numbers, where each fight is written, what's refused and
what's said, and a scene moved over and back. `tests/test_lairs.py` has their own rooms, from made-up ones.

### Creatures

`En_Maker_Creature` (`runtime/src/overlays/actors/ovl_En_Maker_Creature/`), an enemy with any body and up to four attack
cards ("Bodies and attack cards"), on the kit's enemy template. A room's `{"kind": "creature", "creature": "stalfos"}`
is a ready-made one (`makerkit/fighters.py`); the project's `"creatures"` names its own, each starting from a ready-made
one or from nothing; the keys are `makerkit/parts/creatures.py`'s notes. It's a record of `MOD_MAKER_TABLE_CREATURES`
(`ModMakerCreatureRec`), the actor's params its index, one record for all that are the same.

- It stands, wanders, lies buried or walks a beat (`"idle": "patrol"` along its `"path"`, "Things that move") until it
  notices Link, then moves its way (after him, round him, keeping off, away, or not at all) and plays a card now and then,
  one that fits how far off he is; led too far, it goes back home.
- A guard (`"catches": true`) doesn't fight: it sees Link before it (40 degrees either side of the way it faces, nobody
  behind a wall or far over or under it) or right by it, the game's sound for being found stops him, and the scene begins
  again where he came into it. It notices nobody for its room's first three seconds or so, so Link can get away from where
  he lands.
- It takes the game's own effects (stunned, burnt, frozen, lit) and dies the game's way, with what it leaves from the
  game's tables of drops. It counts for its room's clear, may set a project flag as it's beaten and be gone from then
  on, may be seen only with the Lens of Truth, and stands still in a time stop.
- A summon card calls creatures in by name; they go with whoever called them.

### Items

**Slots.** The runtime has thirty pouch items of the kit's item registry, `ITEM_MOD_MAKER_0` to `_29` (ids 0xD2 to
0xEF, `MOD_MAKER_ITEM_SLOTS`), each started by the kit's `new-item` (its line in `src/mod_items.def`, its pouch flag,
its tick box in the item pool, "Maker Item A" to "Z" and "Aa" to "Ad" on the patcher's page, and its line in the
ability registry). Thirty is every id of the kit's items the blank kit leaves (`src/mod_item.h`'s 0xD0 to 0xEF, less
the Developer Kit's and the Journal's), and every entry of the item pool it leaves (its mask's 32 bits, less theirs);
their pouch flags are week event bits (the blank kit leaves 49: 19 are left after them). Each slot costs the code
segment its lines in the registries' tables (`mod_items.def`, `sLooks`, `sAsks`, the ability registry, the pool) and
its two functions (its C button's and its mask's, `MOD_MAKER_ITEM_SLOT_FNS`), and the ROM its stand-in's icon and name.
A pickup's params hold its slot in five bits (`MOD_MAKER_ITEM_SLOT_BITS`), then its once flag's kind and number (the
manifest's `EN_MAKER_ITEM_ONCE_KIND_AT` and `_ID_AT`). A project's item n is slot n: its name, icon and
use are record n of `MOD_MAKER_TABLE_ITEMS` (`ModMakerItemRec`, `runtime/src/mod_maker_item.h`), read when they're asked
for. A slot the project hasn't keeps its stand-in look and does nothing. Their code is the code segment's module
`maker_item` (`runtime/src/code/z_mod_maker_item.c`: the registries call it, and its `frameInput` row a worn mask's
power) and the overlays `En_Maker_Item` (a pickup, or a chest of one) and `En_Maker_Shot` (a press's shots).

**Its true flags.** Each slot's line in the ability registry is an asked line (the kit's `sAsks`, `ModAbilityAsk`:
`src/mod_ability.h`, docs/how-it-works.md, "The boss fight's rules"): its columns are the stand-in's (no flags,
allowed), and `ModMakerItem_Ability` answers from its record whenever the line is read: its use's flags (a heal
`MOD_CAN_HEAL`, magic `MOD_CAN_RESTORE_MAGIC`, a shot `MOD_CAN_DAMAGE | MOD_CAN_REACH_FAR`, a fire shot those and
`MOD_CAN_BURN`, a swing `MOD_CAN_DAMAGE`, a mask `MOD_IS_MASK` and its power's: `MOD_CAN_MOVE_FAR` for a run,
`MOD_CAN_JUMP_HIGH` for a jump; the rest none) and its record's fight rule (`"fight"`). So a boss's rules, a body's
and a minigame's refusals by flag, and the fight's budgets see what each truly does, and a boss can still change its
rule for its own fight.

**The project's `"items"`** (`makerkit/parts/items.py`):

    "items": [{"id": "berry", "name": "Heart Berry", "about": "berry_got", "icon": {...},
               "use": "heal", "amount": 32, "consumed": true}, ...]

- `id`: what the project calls it (its name by default); `name`: what the pause menu shows, `' '` to `'~'`, at most
  128 pixels wide in the game's font (makerkit measures it with the manifest's widths), also a message of the
  project's (`"<id>: name"`) for the other parts' talks and shops; `about`: its box as it's held up, a message of the
  project's text by name, or the text itself;
- `icon`: one of the game's own item icons by name (`"ITEM_ROOM_KEY"`: its C button items and masks, the manifest's
  `ITEM_` values), or a picture of its own, 32x32, packed into the game's icon format (RGBA32): `{"rgba": "rrggbbaa..."}`
  (8192 hex digits, row by row from the top left: what the app makes of a PNG), `{"rgba": [[r, g, b, a], ...]}` or a
  list of 4096 numbers, or `{"rows": [32 strings of 32], "palette": {"r": [r, g, b]}}` (`.` and space clear); or one of Ocarina of Time's
  (`"oot:boomerang"`, `makerkit/oot_icons.py`), a hole filled as its models are, the runtime's stand-in until it is;
- `use`: what its C button does, from a fixed menu: `none` (a key item, to have and show), `heal` (`amount` health,
  16 a heart), `magic`, `rupees`, `flag` (sets `flag`, a project flag or `{"switch": n}`), `shot` (a shot along the
  way Link faces: `damage` 1 to 16, `speed` 4 to 60 units a frame, `reach` 40 to 2000, `color` its streak's), `fire`
  (the same, a fire shot: it lights torches, `Obj_Syokudai`, and burns what fire burns, as a fire arrow), `swing`
  (shots out all round Link, `reach` from him: a blow round him, as a spin's) or `mask` (worn on his face until its
  button's pressed again, `power` `run`, `jump`, `safe_fall`, `hover` or `glide`), and four more, below. A heal or magic goes through the fight's rules
  (`ModBoss_Spend`); a use that would change nothing (full health, the flag set) or can't be (three shots out, a mask
  of the game's on his face, another form) is refused with the error sound and nothing used; `consumed` takes the
  item back once it's used (`ModItem_Take`, off its C buttons too);
  - `throw` (a shot that comes back to his hands through anything, striking both ways, and brings the drops it touches:
    held by the kit's actor holds as it carries them); `smash` (a heavy blow on the ground before him, `reach` wide, that
    breaks what a bomb breaks: he's held for its swing by the kit's `ModHold`); `guard` (for `seconds`, 1 to 60, nothing
    hurts him: his invincibility kept below 0, and a light round him); `return` (its first use marks the spot he stands
    on, its next takes him back there from any scene of the project's, once);
- `element`, of a `shot`, `swing`, `throw` or `smash`: `none`, `fire`, `ice`, `light` or `stun`, an arrow's or a Deku
  Nut's damage bits in place of its own, so what's struck takes it as it takes those;
- `cost`: the magic each use takes, up to 96 (a full double meter), refused without as much;
- `model`, `model_look`, `model_size`: any model of either game's as what flies, or what he swings in a `smash`, in place
  of streaks. What's long flies point first and is held by its handle (`parts/items.py`'s `HELD`: which way a model
  lies), and its usual size suits what it does. Its object is loaded at its first use in a room, so the meter counts it in
  every room; with no space for it the streaks are drawn;
- `fight`: its fight rule (`allowed`, the default; `limited`, a heal or magic within the fight's budget; `refused`);
- a shot (`En_Maker_Shot`, spawned by the press at Link's feet, turned the way he faces, its params the slot) flies
  on the kit's Link's shots (`src/kit/mod_link_shots.inc.c`): its spheres strike what his blows strike, with an
  arrow's damage bits (a fire arrow's for `fire`, a spin's for `swing`), the targets' own tables deciding what a blow
  does, the project's `damage` its blow's; the kit's hit sources (`ModHit_Source`) tell a boss it's an arrow, a fire
  arrow or a spin by the actor. Its streaks are drawn in its colour; walls and the ground stop it; a time stop holds
  it. At most three are out at once;
- a mask is a mask (its line `MOD_IS_MASK`): one at a time, so it's refused while one of the game's is on his face or
  he's in another form, and taken off when he puts one on or changes form (a body that refuses masks refuses it);
  while it's worn its power is asked of the kit every frame (the module's `frameInput`), while the fight's rules allow
  it: a run, `ModLink_SpeedScale` (1.5 times); a jump, `ModLink_JumpOnA` (A held jumps one and a half of his heights,
  its idle claim the input arbiter's owner `MODINPUT_OWNER_MAKER_MASK`); a safe fall, `ModLink_FallScale` 0.

**Its look, wherever the game shows it.** The item registry's looks (`sLooks`, `ModItemLookLoad`: the kit's
`src/mod_item.h`, the one addition to the registry the items needed) ask the module for a slot's icon and name in place
of its line's: the pause menu's pouch, its name panel and its equipping, the C buttons, and a give's hold-up over
Link's head all show the project's. The icon is read straight from the pool's blob table, or loaded from the game's
own icon archive as the interface loads a C button's; the name is drawn from the record into the name panel's 128x16
IA4 in the game's own message font (its glyphs and widths), in the middle. Outside the pause menu each thing in view
draws its own (its pickups, a give's hold-up, a shop's counter): the registry keeps up to `MOD_ITEM_ICONS` (8) icons
in RAM, each a 4 KB block of the actors' heap only while it's drawn (docs/how-it-works.md, "The item registry"), so a
room with eight of a project's items lying in it draws them all (a ninth in view at once waits for a block, drawn with
no icon until one is free).

**How Link gets one.** From a room's `{"kind": "item", "item": "berry", "pos": [x, y, z]}` (`En_Maker_Item`, its params
the slot: its icon turning over its spot while the item is there to get, `ModItem_ToGet`; touched, given at once and
held up with the give kit, its `about` its box). Its pickup is there again the next time its room is entered whenever
the item is there to get again (used up, `consumed`), unless it's a once pickup: `"once": flag`, set as it's taken,
and never there again while it's set (a project flag kept: gone for good; one of the cycle's, `{"switch": n}` or
`{"collectible": n}`: for the cycle), the flag's kind and number in its params past its slot. Or in a chest: a
`{"kind": "chest", "item": "berry", ...}` whose item is one of the project's (its id or name; the puzzles part's chest,
"Puzzles and dungeons", its keys and rules the same) is `En_Maker_Item`'s chest kind, as the game's `En_Box` can't hold
one (its item is a get-item of the game's in 7 bits of its params, and Player has no get-item row for a mod item). It
draws `OBJECT_BOX`'s chest, small, big or ornate, as `En_Box` does, and is solid as it is (its collision through the
kit's solid kit, `ModSolid_Attach`); appears on its switch flag or its room's clear, or falls in, as `En_Box`'s kinds
do; and opens through the give kit's chest of the mod's (`ModChestMod`: A in front of it, Link's opening, the lid, the
item rising, then held up with its `about` box). Its chest flag is set as the item's given, so it stands open and empty
from then on in the cycle, and while Link has the item or it's out of the item pool (`ModItem_ToGet`) it offers no A.
Its params are its slot, its chest bit and fields (`z_en_maker_item.h`), its switch flag its entry's z as `En_Box`'s;
`OBJECT_BOX` goes in its room's object list, and the meter counts it with the overlay and each chest's instance. Or
`"add"`ed to a room of the game's by a place (a chest there too, all but one that appears on a switch flag, which is a
room of the project's own). Another part gives
one with the game id `ctx.item_id(ref, where)` returns for the item a project names (its id or name; `ctx.item_slot`
for the slot), registered in the items part's `prepare` and asked from a part's `put` or `finish`: in C,
`ModItem_Give(play, id)` before Link is let go, or the give kit's `ModGive_Begin` for a hold-up. Owning it is the
registry's saved state, its pouch flag, kept through the Song of Time. A place can need one: `"when": {"item": "key"}`
(there only while Link has it) or `{"not_item": "key"}` (only while it's there for him to get), the runtime's
`MODCOND_ITEM` and `_NOT_ITEM`.

**A second sample** (`projects/gear.json`, route `maker_gear`, played as a test build) tries those: a thrown blade
that strikes, comes back and brings a rupee; a mallet that breaks a boulder; a stunning seed; a ring of fire that takes
magic and lights a torch; a guard no blow gets through; a spot marked and gone back to from the next room; and the two
masks for the air.

The editor's item view (`web/editor/src/boss/items.js`) reads the uses, powers, fight rules, each number's default
and range and the game's icons from this part's app call `tables`.

**The sample** (`projects/items.json`, route `maker_items`): the project's door in South Clock Town (only it: the
door at its spot that needs the key isn't there yet) into the item hall; a thing that hurts; the berry's pickup held up
(its icon over Link's head the pool's, its box the project's message, the item his); the pause menu's pouch showing it
(its icon the pool's blob, its name panel the runtime's drawing of its name, compared with the same drawing made from
the ROM's font) and putting it on C-Left (the C button's icon the pool's); used from there (health up by its amount,
then eaten: off C-Left, not his); the key (the game's room key icon, the pause menu's own copy of it) held up, put on
C-Down and used (its flag set, the lamp that flag shows lit); five pickups (a wand, a fire rod, a spin charm and two
masks) in view at once, every icon in the registry's blocks (the heap noted), each taken; the fight's rules on the
items' true flags (the harness puts a minigame's rules on that refuse what reaches far: the wand's asked line its
use's flags, greyed on C-Left and refused; the mask's its record's, a mask that runs, its rule refused, not greyed);
back out to the town, where the key's door now stands, and through it into the vault: the wand's shot and the charm's
swing each landing a blow on a chuchu (its health down or gone), the fire rod's shot lighting a torch (its switch
flag), the Hare Mask worn making Link's top speed half again as much and off again his own (the Feather Mask's
jump isn't played yet: in one run of two the press found no jump); the gem (an icon of hex digits,
a once pickup) taken (its flag set) and used (rupees, eaten); the vault's chest of the berry (eaten in the hall: there
to get again) opened with A, the berry held up out of it with its box and his, the chest's flag set and its lid open,
then the berry eaten again; and out and into the vault again, the gem's pickup gone though the gem is there to get, and
the chest still open and empty by its flag alone (the berry not his), A at it giving nothing. The harness puts the new
items on C buttons (the pause menu's own equipping is the berry's and the key's), tops up Link's health against the
chuchus and lowers it for the chest's berry to be eaten, each said in its step's notes.

### Cutscenes

Films a maker makes on the editor's timeline: tracks of clips for the camera, words, Link and the project's people, the
screen and sound, played in the game as the kit's cutscenes. The runtime's half is `runtime/parts/cutscenes.py` (the
film's actor, `En_Maker_Cutscene`, started by `new-actor --kind prop`: it keeps no place flag of the kit's, a once film
having a kept flag of the project's; its code in `runtime/src/overlays/actors/ovl_En_Maker_Cutscene/`); makerkit's is
`makerkit/parts/cutscenes.py`, whose notes have every key; the editor's is `web/editor/src/cutscenes/`
(web/editor/README.md, "Cutscenes").

- **A cutscene** (`"cutscenes"`, a record of `MOD_MAKER_TABLE_CUTSCENES`, its clips records of
  `MOD_MAKER_TABLE_CLIPS`, sorted by where they begin) is in a room of one of the project's scenes, and plays three
  ways: an event names it (`"cutscene"`, the event's THEN, instead of a look), Link comes into its room, or he comes in
  through one of its room's doors (`{"door": n}`, n the scene's door by its place in `"doors"`: the film's actor, put
  in the room by makerkit, plays only if Link is in that doorway as the room comes in). Once ever (its own kept flag,
  taken by makerkit past the project's, set as it begins) or each time; Start skips it (after a second), everyone it
  still had to move put where they'd have ended.
- **What its clips do**: the camera (a still shot, a move between two, an orbit round a spot, following or facing
  someone, a two-shot; cut or glide in, a zoom), the latest begun holding it, through the boss kit's camera
  (`ModBossCam`: a glide eases in over its first 30 frames, then the shot is set or followed); words, said by someone
  or no one, either closing by themselves at the clip's end (makerkit writes a copy of the message with a fade) or
  holding the film at the clip's end till the player closes them (the clock holds,
  `ModBossCs`'s text wait); Link and people walking, running, turning, facing, put somewhere, playing an animation
  and posed (below); the screen faded
  out to a colour and in, flashed, shaken or quaking (`ModBossFlash`, `ModBoss_Quake`); music faded in, the music
  faded out (the music arbiter's cue owner) and the game's sounds by name.
- **The animation library**: every animation the game has for Link (675) and for each person's look (the man 12, the
  woman 4, the child 12, the old woman 6, the goron 10, the zora 15, the deku 18, the scholar 5), each by a plain name
  (`wave`, `sit`, `look_around`, `open_arms`...) and Link's in groups (feelings, standing, walking, story moments,
  sitting, items, music, the sword, jumping, hurt, climbing and swimming, riding, his three forms). It's
  `runtime/parts/cutscene_anims.py`'s, written into the manifest (`"animations"`, the part's `manifest_sections`): its
  names and groups are the part's own words, and only each one's address (from the build's ELF, Link's in
  `gameplay_keep` and a look's in its object), length and whether it loops are numbers of the build; the part refuses
  a build whose animations aren't all named. An act clip names one (`"act"`, Link's or the person's look's), and
  plays it at a speed (0 holds one frame: a pose of it), from a first frame to a last, looped or once (its library's
  own by default), blended in over some frames; it lasts its animation by default, and they keep its last frame (or
  keep looping) until their next walk or act. Link plays it through `ModBoss_PlayerActEx`, a person through the cast
  row (`anim`, `animStart`, `animEnd`, `animSpeed`, `animBlend`, a new `animSerial` each time), their own update
  changing their skeleton's animation.
- **The rig** (a pose clip, `"do": "pose"`): the kit's pose layer (`src/mod_pose.h`; docs/how-it-works.md, "Poses:
  bends layered over an animation"): fifteen joints (`JOINTS`: the hips, chest, head, shoulders, elbows, wrists, hips
  of the legs, knees and ankles), each bent by three angles about the character's own axes, so the same pose fits Link
  and every look (a look without a joint, as the old woman's legs, has a 0 in its row of the rig and shows nothing
  there). Its keys (`"keys"`: `"at"` seconds into the clip, `"ease"` into it from the one before, or `"step"`, and
  `"bends"`), records of `MOD_MAKER_TABLE_POSE_KEYS` (the cutscene's `firstKey` and `keyCount`), are eased
  one into the next by the film each frame (`EnMakerCutscene_Poses`) and laid over whatever they're playing: Link's
  with `ModPose_Link`, a person's through their cast row's `pose`, their skeleton's `ModSkel_Pose`. It lets go at the
  clip's end, or keeps its last key to the film's end (`"hold"`); `"name"` is the editor's label (the ready animation it
  began from). `"exact"` makes it the whole stance: the arms and legs from hanging straight (the pose layer's `straight`)
  and not from what they're playing, eased into over the first key and out over the last.
- **Moves that leave the ground**: a key can also say how far it has them from where they stood as the clip began
  (`"move"`: to their left, up, ahead), how far spun round (`"spin"`) and turned head over heels (`"flip"`), in degrees
  and any number of times. The film puts them there each frame (`EnMakerCutscene_Moves`; up is the pose's `lift`, over
  the floor they stand on), and they stay where the last key puts them, back on the ground.
- **Stop motion** (a `"puppet"` clip): pictures, each held `"each"` frames (times its own `"hold"`), and in each the
  dolls: Link and people, where they stand, face and how they're bent. makerkit writes a clip for each doll with a key for
  each picture that changes it (`EN_MAKER_CUTSCENE_DO_PUPPET`), stepped to and never eased. From the film's first picture
  to its last a doll is held on one frame of its idle and drawn straight before its bends, so it looks as it was posed;
  then it comes back to life where it stands.
- **How long a film can be**: 200 clips, 12000 keys and five minutes. The film's actor takes its clips' block from the
  actors' heap as long as it's there, and reads its keys two at a time.
- **How**: everything waits on the side gate (`ModEvent_CanStartCutscene`) and then begins as the boss kit's
  cutscenes do (`ModBossCsGate`, `ModBossCs_Begin`: Link held, the clock stopped, the songs kept); everything it does
  runs from its update, so a time stop holds the film, its fades and its cast. People are in the people part's actor
  (`En_Maker_Person`): overlays can't call each other, so the film moves them through the code segment's cast rows
  (`gModMakerCast`, `mod_maker.h`): a row taken for a person is where they stand and face and whether they speak, and
  the person's own update follows it until the film gives it back.
- **The sample**, `projects/cutscenes.json` ("The Little Stage"): an event's film (Ada walks up, turns to Link and
  speaks, the camera gliding round them), a door's (the hall's camera round a spot, Link walking in, a fade and a
  shake), and another event's: ten pictures of stop motion, then two epic animations with their flashes and sounds. Its
  play test, `maker_cutscenes` (`runtime/tools/playtest/route_parts/maker_cutscenes.py`): the event's box walked into
  and the film begun, its record the pool's, Ada in its cast and at her walk's end; the waiting box up with the clock
  running under it, held at its clip's end until A; the box that closes itself, the film over, its cast given back and
  its once flag set; the event played again and the film not; the hall's film begun at its door and skipped with Start,
  Link where his walk would have ended and the fill off; and under the waiting box, Link's held pose asked of the pose
  layer (its last key's bends), Ada playing her look's animation and posed through her cast row, her pose let go with
  its clip once A goes on; the stop motion's every picture on Link and Ada, his limbs drawn as he was posed; and the
  epic animations as high, as far and as many times round as their keys say.

## Text and icons in the editor

The project's text and its items' own icons in the editor (`web/editor/`, its design and the contract between its
parts in `web/editor/DESIGN.md`): components that take plain data as props and answer through callbacks, put into the
text and item views by the editor's second round (`web/editor/src/boss/`:
[its README](web/editor/README.md#the-boss-items-and-text)).

- `src/text/layout.js`: `layoutMessage(text, manifest, box, {name})`, a message read in the page, with no Python, as
  makerkit's check reads it (`makerkit/text.py`'s `encode`): its boxes, their lines, each line's place in the text and
  its width in the game's pixels (a letter its font width times 0.75, dropped to a whole pixel, from the manifest's
  `font_widths`; a space 6, a button's glyph 12, Link's name 64, at his widest, a shift its pixels), the box's most
  (the manifest's `box_line_max` for the box's type), its bytes, and every problem: a line past its box's most (from
  the letter, glyph, name or shift that goes past), a fifth line in a box, a letter the font hasn't, a mark makerkit
  doesn't know or a number it doesn't take, choices that aren't their box's last lines, past 1280 bytes, a box that
  isn't one. The first is makerkit's own error, its code and its words, at the same line; the rest go on past it, where
  makerkit stops at the first.
  `messageBox(project, name)`, the box a message is shown in as makerkit writes it: its own, or, naming none, a
  title card's for one a scene or a boss names as its `"title"`, else the plain box.
- `src/text/preview.js`: `MessagePreview` (`text`, `box`, `manifest`; `name`, `scale`), the message in the game's box
  as the game draws it (`z_message.c`): each box 256 by 64, its lines from 31 in and 12 apart (one or two lines lower
  in the box, as the game puts them), dark, a dark blue for Tatl's, wood for a sign's, and none for a title card; its
  boxes one after another with their numbers; the game's text colours (the wood's own on a sign, each box starting
  white, as the game draws it) and the buttons' glyphs in theirs; Link's name as wide as his widest; a choice's arrow by its box's last lines;
  pauses, fades, sounds, quick text, a box that stays and a box after a wait as small marks; the box's most a faint
  line and what's past it red. The letters are a near web font, each in a cell its game width wide: the widths are
  the game's, the font isn't (nothing of the ROM's font is in the editor).
- `src/text/editor.js`: `MessageEditor` (`name`, `text`, `box`, `manifest`, `onChange`; `onBoxChange` to offer the
  box): the text typed with a button for every mark (a colour, round the selection; a new line and a new box; two or
  three choices; a button's glyph; Link's name; a pause, a box after a wait, a fade, a sound, a shift of the frames or
  number given; quick text; a box that stays), so the maker never types one; beside each line of the text the box and
  line it starts and its width, a wrong one marked; in the text, what's past the box's most and each wrong mark
  marked; under it each problem by its line, in plain words with makerkit's own under them (a click takes the caret
  there); the preview beside it, live.
- `src/items/icon.js`: `IconPainter` (`value`, `onChange`): an item's own icon (items part, "Items" above), 32 by 32
  RGBA32, painted on a grid with the pencil (a click or a stroke), the fill, the eyedropper and the eraser (the format
  has alpha), any colour with its alpha, its colours and a few others to pick; undo and redo in the painter; Import, a
  PNG from the maker's machine fitted in whole (its shape kept, in the middle, the rest clear: made smaller by each
  pixel's share, larger by the nearest pixel); a preview at the game's size and twice it. It reads every form the
  project holds an icon in, and writes it back as it came while it can: `"rows"` and `"palette"` while every pixel is
  clear or opaque and the colours fit the palette's letters (its letters kept, a new colour a new letter), the 8192 hex
  digits of `"rgba"` otherwise, and for an imported PNG; a clear pixel is 0, 0, 0, 0. One of the game's icons
  (`"ITEM_ROOM_KEY"`) isn't painted: the painter offers a picture of its own, and undo gives the game's back.

makerkit's side: `text.measure(S, message, box, name)` (`makerkit/text.py`'s `APP_CALLS`, the worker's
`kit.call("text.measure", ...)`), the check's own reading of one message: each line's box and width as it read them,
the widest, the bytes, the box's most, and its first problem's code and words. `maker/tests/text_cases.py` writes the
cases the editor's layout is tested against, each with `measure`'s answer: every message of every sample as the check
writes it (a scene's title in its title box, the parts' own messages too), made-up ones at the edges in every box (a
line exactly as wide as its box takes and one letter more, a word too long for a line, a glyph, Link's name or a
shift that goes past, every mark with good and bad numbers, marks makerkit doesn't know, letters the font hasn't, four
lines and five, new boxes and boxes after a wait, choices, the bytes' limit, a box that isn't one) and 400 random ones,
seeded. They hold no more of the ROM than the manifest's widths, as makerkit's answers: write them outside the
repository.

The check's reading changed with the editor (`encode`): `{break-delayed:N}` starts a new box, as `{break}` does (the
game's box break after a wait: its lines were counted in the box before it, and its first line's width added to the
last line's); a glyph, Link's name and a shift count against the box's most as a letter does (only a letter was
measured, so a line could end past it with a button); a mark's number is the digits 0 to 9 (`{delay:²}` stopped
makerkit, and `{delay:٣}` was taken as 3). Every sample's messages are written as they were. Not counted, as before:
the game starts a three-choice message's lines 22 pixels further right and indents a choice's line 16 more (textkit's
`limit` counts them for the kit's own text), and shows nothing after a `{fade:N}` (its box closes); makerkit and the
editor read those as plain lines.

The pages: `web/editor/dev/text.html` (every sample's message in the editor, and some made up, one in every box;
`?gallery` every preview at once; `?message=SAMPLE/NAME` one; `?cases=FILE` the layout checked against the cases) and
`web/editor/dev/icon.html` (each item of the items sample in the painter, and one with none; `?item=ID`), served as
the build page's folder is: `dist/editor/dev/`, `runtime.json` and `samples/` two folders up.

    node maker/web/editor/dev/test-text.js [--out maker/out] [--work DIR] [--shots DIR]

tests them in headless Chromium (Playwright, installed already), from a server of its own that lays out the repository's
files as the build page's folder: the cases written (`text_cases.py`, into its work folder) and every one laid out alike
(each first problem's code, words and line, each line's box and width as far as makerkit read, the widest and the bytes;
each message of a sample's text in the box makerkit gives it); in the editor, marks put in at the caret from their
buttons (a new box, a colour round the selection, a glyph, a pause, choices), the preview and `onChange` following, a
line typed too wide warned at its own line in makerkit's words (`measure`'s, run on the same text), then mended; in the
painter, the pencil, a stroke, the fill, undo and redo, the eraser and the eyedropper on a rows icon, a hex one painted,
a PNG made in the test imported and fitted, and a game's icon given one of its own and undone, each value checked by
makerkit (the items sample with it in checks clean) and drawn alike (makerkit's pixels of it are the painter's
preview's). Screenshots go to `--shots` (`/tmp/p4-text-shots` by default).

## Adding a part

A part of the runtime is:

- `runtime/parts/<part>.py`: `commands(kit)` (the kit's commands, such as `kit.kit("new-actor", ...)`),
  `edits(kit)` (its own edits of the copy: `kit.edit` and `kit.sub` stop unless the text is there exactly as often as
  said), `MANIFEST_INCLUDES` and `MANIFEST` (the numbers makerkit needs: its actors' ids, its records' sizes) and
  `ROUTE_PARTS` (its play test file);
- its actors' code under `runtime/src/` (the kit's layout), each started by `new-actor` and keeping every rule of the
  kit's (CLAUDE.md), its record a struct in its own header;
- `makerkit/parts/<part>.py`: `prepare(ctx)` (its tables, `ctx.declare`, and its kinds, `ctx.kinds[name] = put`) and,
  if it needs it, `finish(ctx)`; a kind's `put(ctx, item, where)` returns the actor entry's (actor, params, object);
- a sample project in `projects/` with its route, and its section here.

Memory decides where its code lives, as in the kit: an actor's code in its overlay, and only what every part needs in
the code segment (`runtime/src/code/z_mod_maker.c`).
