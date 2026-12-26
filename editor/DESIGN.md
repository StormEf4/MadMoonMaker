# The editor: its design, and the contract its parts share

Phase 4 of the Zelda maker (the plan's "The editor"). A maker who doesn't code makes a whole project in a browser: rooms
drawn on a grid and seen in 3D, each scene's map with its ways, things placed, puzzles, people and their talks, a boss
from attack cards, items, text, flags, live checks with the memory meter, and one button that builds the patch.
Test-play in the app is phase 5. Everything runs on the maker's own machine: their ROM is read by the page and never
sent anywhere, and nothing is uploaded.

The editor is written by several agents at once, each a part. This file is what they share: change it only with the
lead (the thread's Claude), and say so in your report.

## The stack

- Static files, ES modules, no build step. Preact 11 with its hooks and htm 3 (`vendor/`, see its README), written as
  `html\`...\`` templates. Every module imports them from `src/lib/html.js`, never from `vendor/` itself. three.js
  (MIT) for the 3D view, vendored the same way by the part that first needs it.
- Python is makerkit in Pyodide, in a module Web Worker (`src/kit/worker.js`), so the page never stalls. It loads
  Pyodide as the build page does (`maker/web/build.html`: the pinned version, its script's hash checked before it runs;
  `?pyodide=/path/` a local copy of the same version), then `makerkit.zip`, `runtime.json` and `runtime.bps`.
- `maker/web/make-page.py` writes the editor into `dist/editor/` beside the build page: the editor's folder as it is
  (read from the folder, never listed by hand) and `maker/schema/` as `dist/editor/schema/`; the editor shares
  `dist/`'s makerkit.zip, runtime files and samples.
- The maker's ROM is kept in the browser's IndexedDB once chosen (checked by its SHA-1, as the build page does), so
  it's chosen once. A project autosaves to IndexedDB; Open and Save use files (the File System Access API where the
  browser has it, a file picker and a download where not).

## The screen

- Top bar: the project's name; New (blank, or one of the samples), Open, Save; Undo and Redo; the check's state
  (checking, its errors and warnings, or all good); the ROM (chosen or not); Play (this room, or from the start: the
  game in the editor); Build, which saves the patch and the ROM for an emulator to the maker's machine.
- Left: the project's tree. Project (its name, about and start), Scenes (each with its rooms), Places (things added to
  the game's own rooms), Items, People and talks, Boss cards, Text, Flags. Each section has its add button.
- Middle: the view of what's chosen. Right: the inspector, for the one thing chosen in a view (a room's thing, a piece,
  a way).
- Bottom: Problems (each error and warning where it is: a click goes there and marks the field) and the Meter (each
  room's heap and object space as bars, with its warnings). With no problems and Problems shown, the panel is only its
  head ("No problems: it can be built"), so the middle gets the height.

## Where things are: JSON Pointers

The project is one JSON value, the same as its file. Every place in it is a JSON Pointer (RFC 6901), the same paths
makerkit's diagnostics carry, and the address's hash is the pointer of what's shown (`#/scenes/0/rooms/2`). Views,
the tree, the problems and the inspector all speak in pointers.

## The contract (files under `src/`)

- `store.js`: the project and its history.
  - `store.project`; `store.get(ptr)`; `store.set(ptr, value, label)`; `store.update(ptr, fn, label)`;
    `store.insert(ptr, value, label)` (into an array at the pointer's index, `-` at its end); `store.remove(ptr,
    label)`; `store.move(from, to, label)`; `store.batch(label, fn)` (the changes `fn` makes, one step of the undo);
    `store.undo()`, `store.redo()`; `store.load(project, {name})`; `store.subscribe(fn)`.
  - Changes are immutable (each copies the objects on its path), so a part compares by identity.
  - `useProject(selector)`: a hook that re-renders only when what it selects changes.
- `nav.js`: `navigate(ptr, {focus})`, `useRoute()` (the pointer shown); `select(ptr)` and `useSelection()` (the thing
  the inspector shows).
- `views.js`: the registries.
  - `registerView({id, match, priority, component})`: the middle view for a pointer. `match(ptr)` answers its params or
    null; the highest priority that matches wins. The shell's own view, the schema form, matches every pointer at
    priority 0.
  - `registerInspector({id, match, priority, component})`: the inspector for a chosen thing, `match(ptr, value)` (a
    room's thing by its `kind`, a piece, a way). The shell's own is the schema form, at priority 0.
  - A part registers its views in its own `src/<part>/index.js`, and adds one import line for it to `src/parts.js`.
- `kit.js`, the worker's client:
  - `kit.ready`; `kit.check(project)` (makerkit.api.check: `{ok, error, diagnostics, measures, times}`);
    `kit.build(project)` (makerkit.api.build, needs the ROM); `kit.place(project, ptr)`; `kit.setRom(bytes)` (`{ok,
    sha1, error}`).
  - `kit.call("module.function", ...args)`: the app's own calls. A makerkit module lists them in its `APP_CALLS` (a
    tuple of names); each is called as `function(S, *args)`, `S` the worker's state (`S.manifest` the runtime's
    `Runtime`, `S.plain` the ROM's .z64 bytes or None, `S.bps` runtime.bps). Its answer is JSON-able: dicts, lists,
    numbers, strings, and bytes (which arrive as a Uint8Array). Nothing else is callable.
- `refs.js`: where each message, talk, card, flag and item is named, found by walking the project with its format:
  `uses(project)`, `usesOf(kind, name)`; `renameRef(kind, from, to)`, one renamed with every use of it, one step of
  the undo (the shell's rename in a view's head calls it).
- `checks.js`: the latest check, run again after each change (about 300 ms after the last edit; a change while a check
  runs makes that answer stale, and it's dropped). `useProblems(prefix)`: the diagnostics at or under a pointer, so a
  field shows its own; `useMeter()`.
- `manifest.js`: `manifest`, the runtime's runtime.json, and its lists for pickers: actors, objects, songs
  (`sequences`), the game's scenes and entrances, font widths and box widths.
- `forms/`: `SchemaForm({schema, ptr})` builds a form from `maker/schema/`'s files: objects, lists of things (add,
  remove, reorder), `anyOf` and the `if`/`then` by `kind`, enums, numbers with their minimum and maximum, and a picker
  for each of `common.schema.json`'s kinds (pos, yaw, color, message, flag, switch flag, entrance, actor, object, song,
  gi, item, time). Each field reads and writes its own pointer through the store and shows the problems at it. A part
  uses the same fields in its own views.
- `ui/`: the shared pieces (buttons, panels, lists, tabs, a canvas that follows its box's size, menus) and the look,
  The temple and the map (`theme.css`'s variables, light and dark: the green stone frame, gold, vellum panels, the
  stage, the type, the radius scale and the motion; README.md, "Adding to it", its look). A closing dialog or bubble leaves an afterimage that
  sinks away (`motion.js`, `useLeave`), inert, so nothing finds it. A menu is `Menu`, or a part's own popover on `useMenu()` (open, shut on a click
  away or Escape, the focus given back to its button) and `menuKeys` (the arrow keys, Home and End among its items),
  so every menu answers the keyboard the same way.

A part's component takes what it shows and the pointer it edits as props, and reads and writes the project only through
the store: one that the shell doesn't host yet (round 1's) takes plain data as props and answers through callbacks
(`onChange`, `onPick`), and round 2 wires it to the store.

## Simple mode (EASY.md)

Simple mode is the editor for anyone, over the same project: one room as big as the window, a palette of pictures,
plain words, connections drawn. Its plan, its words and its four lanes are EASY.md; its contract adds `src/mode.js`
(simple or advanced), simple views at priority 20 that match only in simple mode, `src/ui/art.js` (the parts'
pictures), `src/ui/sfx.js` (little sounds), `src/rooms/palette.js` (the parts each lane offers in the palette) and
`src/rooms/overlays.js` (what other parts draw over a room's plan).
Advanced mode is the editor as below.

## Round 1: four parts at once

1. **shell**: everything above, usable from start to end on all six samples with the schema forms alone; its tests.
2. **room3d**: `makerkit/preview.py` (`APP_CALLS`): `scene(S, project, scene)`, every room of a scene as the game will
   draw it (from `rooms.translate` and `scenekit`, the build's own translation): its triangles (positions, colours,
   UVs, a texture each), its textures (RGBA), and markers (spawns, things put, pieces, ways, exits) in the game's units;
   `textures(S)`, a swatch of every texture a look can name. `src/rooms/room3d.js`, the `Room3D` component on three.js:
   a room or the whole scene, orbit and zoom, the markers, a pick that answers the cell or the marker under the
   pointer. A page in `dev/` shows it from a fixture (`python3 -m makerkit.preview`).
3. **places**: the game's rooms, read from the maker's own ROM in the worker. `makerkit/gameroom.py` (`APP_CALLS`):
   `scenes(S)`, each game scene a place can go in (its name, its rooms); `room(S, scene, room)`, its collision (floors
   and walls), spawns and actors; and what the manifest needs for it (each game scene's files). `src/places/picker.js`,
   the `GameRoomPicker` component: the room from above, floors shaded by height, zoom and pan, a click on a floor that
   sets a place's `pos` (on the floor) and `yaw`. A page in `dev/` shows it from a fixture read from the ROM (kept in
   /tmp, never committed: it's the ROM's).
4. **text and icons**: `src/text/`: a message drawn in the game's box at its real width and line count (the manifest's
   `font_widths` and `box_line_max`, and the codes `makerkit/text.py` reads: colours, new boxes, choices, pauses), and
   `MessageEditor`, one message with its preview and a warning as it's typed that agrees with makerkit's own check.
   `src/items/icon.js`, `IconPainter`: the items part's icon, painted, or a PNG imported and fitted. Pages in `dev/`.

## Round 2: four parts at once, on round 1's merge

- **rooms**: the room view: its grid painted with the legend's letters (heights, pits, slopes, stairs, water, walls,
  exits, looks), pieces and things placed and moved on cells, spawns, the look and its texture swatches, and the 3D view
  beside it.
- **map**: the scene view: its rooms laid out by `at` and moved by dragging, the ways between them (their kind and
  lock), the keys and what they open, spawns and exits; a scene's title, kind and music; Places with the game room
  picker; the project's start.
- **puzzles and people**: the inspectors of every kind of thing put in a room; events (when and then); people (look,
  hours over the three days, shop); talks as a tree of lines and choices.
- **boss, items and text**: the boss's inspector (phases, a deck of cards with their weights, its look, title, music,
  reward and warp) and the project's cards; items (name, icon, use); the text view (every message, its preview); the
  flags.

## Every part keeps to these

- Its own copy of the repository and its own branch; the lead merges.
- Nothing from a ROM is committed: no ROM bytes, no frames of the game, no fixture read from the ROM (those stay in
  /tmp). The patch is the only thing ever shared.
- makerkit stays standard-library Python, the same in CPython and Pyodide.
- Its tests are Playwright in headless Chromium: round 1's on its own pages, round 2's in
  `tests/<part>.js`, run by the shell's `test-editor.js`.
- A field kept when it loses focus (a name, a letter) holds what's typed as a draft, `null` while nothing is typed and
  the stored value shown then; never an effect that copies the stored value into its state (run a frame after the
  field opens, it wipes what was typed in that frame); and it keeps the input's own value (`e.currentTarget.value`),
  never a closure's (a blur can come before the render that saw the last key).
