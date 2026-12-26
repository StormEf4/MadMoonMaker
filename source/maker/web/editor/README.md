# The editor

The Zelda maker's editor: a whole project made in a browser by someone who doesn't code. Its design, and the contract
its parts share, is [DESIGN.md](DESIGN.md), and simple mode, the editor for anyone, is [EASY.md](EASY.md); this file is
how to make it, serve it and test it, what each file does, and how a part adds to it. Static ES modules, no build step:
Preact 11 and htm 3 (`vendor/`), imported only through `src/lib/html.js`. makerkit runs in Pyodide in a module worker,
so the page never stalls. Everything stays on the maker's machine: the ROM is read by the page and kept in the browser's
IndexedDB, the project autosaves there, and nothing is uploaded.

## Making it, serving it

    python3 maker/web/make-page.py [--out maker/out] [--dist maker/web/dist]
    python3 -m http.server --directory maker/web/dist

`make-page.py` writes the build page's folder (`dist/`: build.html, makerkit.zip, runtime.bps, runtime.json, the
samples, version.json) and the editor beside it, in `dist/editor/`: this folder as it is (read from the folder, never
listed by hand) and the project's format, `maker/schema/`, as `dist/editor/schema/`. The editor reads the page's files
from `../`. Open `http://localhost:8000/editor/`. Python is Pyodide from cdn.jsdelivr.net, pinned to one version
(`src/kit/worker.js`: `PYODIDE_VERSION` and `PYODIDE_SHA384`, the hash of its `pyodide.mjs`, checked before it runs:
it's fetched, hashed, and imported from a blob URL of the very bytes checked), or a local copy of the same version with
`?pyodide=/path/` (a path on the same server). `?pickers=0` uses a file input and a download for Open and Save even
where the browser has the File System Access API (the tests use it).

## Testing

    node maker/web/editor/test-editor.js --rom YOUR_ROM.z64 --pyodide PYODIDE_DIR [--out maker/out] [--work DIR]

`PYODIDE_DIR` is the npm package of the pinned version, unpacked (`npm pack pyodide@314.0.8`); its `pyodide.mjs` is
checked against the editor's pinned hash first. Playwright and its Chromium must be installed already. It makes the
folder, serves it, builds every sample on the command line (`python3 -m makerkit build`), and plays the editor in
headless Chromium: every sample opened, its tree showing every part (each scene, room, place, item, talk, person, card,
message and flag) and each part's view shown, its check the same as CPython's; a field edited through its form, the
check run again, undone and redone with the keys and the buttons; mistakes (one typed, one put deep in a room's
things) in Problems, a click going to each and marking its field; a key the format doesn't know shown and kept, a
variant switched, a thing's kind changed; the meter's rooms; the ROM refused when it isn't one, then kept through a
reload; every sample built in the editor, its patch the command line's byte for byte, its ROM saved; Save writing an
unchanged project as its very file and an edited one as a file that opens to the same project and saves again to the
same bytes; the autosave through a reload. Then it runs every `tests/<part>.js` (below). It prints the times; the
samples take about 40 seconds, and the whole run with every part's test about three and a half minutes (test-play's
about 20 seconds of it). Chromium is launched with WebGL 2 by SwiftShader (`--use-angle=swiftshader
--enable-unsafe-swiftshader`), which the emulator needs ("Test-play").

## The files

| File | What it does |
| --- | --- |
| `index.html` | the page: the look and `src/main.js` |
| `src/main.js` | the start: the manifest and the format read, the autosave or a blank project, the screen; `window.editor` for the tests |
| `src/mode.js` | simple or advanced (EASY.md): `useMode`, `isSimple`, `setMode`; `?mode=` in the address |
| `src/parts.js` | one import line for each part's `src/<part>/index.js` |
| `src/store.js` | the project and its history: `store`, `useProject`, `useStore` |
| `src/nav.js` | the route (the address's hash is the pointer shown, and a field to mark) and the selection |
| `src/views.js` | the registries: `registerView`, `registerInspector` |
| `src/kit.js` | the worker's client: `kit.ready`, `check`, `build`, `place`, `setRom`, `call`; `useKit` |
| `src/kit/worker.js` | Pyodide (pinned, its hash checked), makerkit.zip unpacked, the worker's Python and its calls |
| `src/checks.js` | the check after each change (300 ms, stale answers dropped): `useCheck`, `useProblems`, `useMeter` |
| `src/manifest.js` | runtime.json and the pickers' lists |
| `src/forms/schema.js` | the format's files and their reading: `$ref`, anyOf, if/then by a kind, defaults, `schemaAt` |
| `src/forms/fields.js` | the form's fields: objects, lists, groups by name, variants, kinds, enums, numbers, words |
| `src/forms/pickers.js` | a picker for each of `common.schema.json`'s kinds |
| `src/forms/songs.js` | `SongSelect`: a song of Majora's Mask's or, in groups, of Ocarina of Time's (`ootLists.songs`), and a song in words |
| `src/forms/inputs.js` | the plain inputs and a field's row; `FormContext` |
| `src/forms/index.js` | `SchemaForm`, and what a part takes from the forms |
| `src/ui/index.js`, `theme.css`, `ornament.css` | the shared pieces (buttons, icons, panels, tabs, menus, a canvas, toasts, badges) and the look; toasts show on a view's `data-toast-home` where it has one (the room views'), else in the middle of the bottom panel's head (advanced) or above the room strip (simple: the newest alone), and over an open dialog at the window's foot; one that offers Undo goes with the project's next step |
| `src/ui/art.js`, `marks.js`, `sfx.js` | the parts' pictures (`registerArt`, `Art`), the moon mark and the little sounds (`sfx`), for simple mode (EASY.md) |
| `src/look/` | the editor dressed as the game, from the maker's own ROM (below, "The game's look") |
| `src/ui/tip.js` | `Tip` and `tipProps(text, where)`: the short tip a picture or a button shows on hover and on the keyboard's focus, for every part (below, "Simple mode: the frame") |
| `src/easy/` | simple mode's frame: its top bar, the room strip, the welcome (its examples drawn as dungeons by `dungeonpic.js`), Build's dialog, Help, the tour and the project's dialog (below, "Simple mode: the frame") |
| `src/refs.js` | where each message, talk, card, flag and item is named (a walk of the project with its format), and a rename that takes every use along, one step of the undo |
| `src/boss/` | the boss, items and text part (below): the boss, its cards, the items, the text and the flags |
| `src/app/` | the shell's own screen: the tree and its new entries (`outline.js`, `tree.js`), the top bar, the middle and the inspector (`formview.js`), Problems and the meter (`bottom.js`), files and the autosave, the ROM and Build; the opening (`opening.js`, `copies.js`: below, "The opening"); how a project's game begins (`begins.js`: maker/README.md, "How its game begins") |
| `src/lib/` | `html.js` (Preact and htm), `pointer.js` (JSON Pointers and the immutable changes), `idb.js` |
| `src/cutscenes/` | the cutscenes part: the list of a project's cutscenes and a cutscene's editor, its timeline, its preview through the film's camera, its clip panel and recipes, the animation library, the rig, the ready animations and the puppet studio (below, "Cutscenes") |
| `src/people/` | the puzzles' and people's part: each kind of room thing's inspector, a person's editor, a talk's tree (below, "Puzzles and people") |
| `src/rooms/overlays.js` | what other parts draw over a room's plan (`registerRoomOverlay`; the plan's `watch` and `addLayer`) |
| `src/rooms/palette.js` | simple mode's palette: the parts each lane registers (`registerCategory`, `registerPart`) |
| `src/rooms/` | the rooms part: a room's view (its plan, its tools, its brushes, its look, its 3D view) and the pieces' inspector (below, "Rooms"); `room3d.js`, `Room3D` (maker/README.md, "The 3D view"); where a thing stands (`spots.js`) and what moves (`movers.js`, `paths.js`: below, "Simple mode: the parts that move") |
| `src/map/` | the map part: a scene's map, its ways, keys, spawns and 3D view, the places in the game's rooms and the project's start (below) |
| `src/models/` | the game's models: the picker, their pictures and bodies from the maker's ROM, a model's settings (below, "The game's models"); `first.js`, the few pictures kept for the next visit's first screen (below, "The opening") |
| `src/props/` | the game's own things: their parts of the palette, their words, looks and settings (below, "Simple mode: the game's own things") |
| `src/wires/` | simple mode's bubbles and connections (below, "Simple mode: connections, bubbles and the map"), and the path of what goes along one (`path.js`, `mover-body.js`: "Simple mode: the parts that move") |
| `src/places/` | `GameRoomPicker`, a game room from above (maker/README.md, "The game's rooms") |
| `src/play/` | test-play: the Play button and menu, the check and the test build, the play view over the editor with the game in the emulator's host page and what the live block says (below, "Test-play"); its controls (`input.js`, `controls.js`, `pad.js`: "The controls") |
| `src/text/`, `src/items/` | a message's layout, preview and `MessageEditor`; `IconPainter` (maker/README.md, "Text and icons in the editor") |
| `test-editor.js`, `tests/` | the test, and the parts' tests |

## Where things are

The project is one JSON value, its file's. Every place in it is a JSON Pointer (`/scenes/0/rooms/2`), the paths of
makerkit's diagnostics; the address's hash is the pointer shown. `navigate(ptr, {focus})` shows a thing and marks a
field in it (a problem's click: the nearest thing of its own above the problem's pointer, and the field itself);
`select(ptr)` shows a thing in the inspector. The tree's things are the shell's `outline.js`: a scene, a room, a place,
an item, a talk, a card and a message have views of their own (a form shows them as links); a person is a room's thing
(its view the person's editor, "Puzzles and people"); a flag is shown in the flags' list. A message, a talk and a card
are renamed in their view's header (the key renamed in place), and a flag in the flags' view: everything that names it
(a `say`, a person's `talk`, a boss's phase, a reward's flag...) is renamed with it, the same step of the undo
(`src/refs.js`, below).

Every change goes through the store (`store.set`, `update`, `insert`, `remove`, `move`, `batch`), one step of the undo
each (a run of typing in one field is one step), and copies only the objects on its path, so a component compares by
identity: `useProject((p) => p.scenes[0])` renders again only when that scene changes.

## Adding to it

**A view.** In `src/<part>/index.js`:

    import { html } from "../lib/html.js";
    import { registerView } from "../views.js";
    import { store, useProject } from "../store.js";
    import { get } from "../lib/pointer.js";

    function RoomView({ ptr }) {
      const room = useProject((p) => get(p, ptr));
      return html`<div>...</div>`;  // writes with store.set(ptr + "/height", 300, "edit height")
    }
    registerView({ id: "room", priority: 10, component: RoomView,
                   match: (ptr) => (/^\/scenes\/\d+\/rooms\/\d+$/.test(ptr) ? {} : null) });

and one line in `src/parts.js`: `import "./<part>/index.js";`. The highest priority that matches wins; the shell's
schema form matches every pointer at 0, so whatever a part doesn't show still has its form. A view can put the same
fields in itself: `SchemaForm({ptr})` for a whole value, or `Field` with `schemaAt(ptr, store.project)` for one.

**An inspector.** The same, with `registerInspector` and `match(ptr, value)` (a room's thing by its `kind`, a piece, a
way); a view chooses a thing with `select(ptr)`.

**An app call.** A makerkit module lists it in its `APP_CALLS`, and the editor calls it through the worker:

    # makerkit/preview.py
    APP_CALLS = ("scene",)

    def scene(S, project, name):   # S.manifest: the Runtime; S.plain: the ROM's .z64 bytes or None; S.bps
        return {"triangles": [...], "texture": b"..."}

    // the editor
    const answer = await kit.call("preview.scene", store.project, "keep");

Arguments and answers are JSON-able (None arrives as null), and bytes go both ways (a `Uint8Array` in JavaScript).
Nothing a module doesn't list is callable. `makerkit/appinfo.py` is the first (`info`: the runtime and the format).

**A test.** `tests/<part>.js` exports an async function; `test-editor.js` runs each one it finds after its own steps,
with the editor loaded and the ROM chosen:

    module.exports = async ({ page, base, url, simpleUrl, editor, waitFor, rom, out, dist, work }) => {
      await page.click('[data-tree="/scenes/0/rooms/0"] .t-go');
      if (!await page.$(".my-room-view")) throw new Error("the room view isn't shown");
    };

`editor(fn, arg)` runs a function in the page (`window.editor` has the store, the kit, the checks and the route);
`waitFor(fn, what, ms, arg)` waits on one. A test throws to fail. The page is in advanced mode (`url` has
`&mode=advanced`); a test of simple mode (EASY.md) loads `simpleUrl` itself, and the page it leaves is loaded at `url`
again before the next test.

**The look.** The temple and the map (EASY.md, rule 10): every colour and size is a variable of `src/ui/theme.css`,
light and dark (the system's, or the top bar's choice); a part uses them, and the shared pieces of `src/ui/`, rather
than its own. The frame (the top bars, simple mode's rail and room strip) is green stone edged in gold; panels and
dialogs are map vellum (mossy slate in dark); the room's plan, the map and the 3D view sit on the dark stage (`--stage`,
which `plan.js`'s `MAP.ground` and `room3d.js`'s clear colour match), with the zoom and the 3D peek as dark glass. What
an element is made of (the carved frame, scooped corners, slots, the cursor's gold corners, filigree, the heart lamp,
the magic meter) is `src/ui/ornament.css`'s, in one place, inside `:root { }` so that it's kept over a part's own
stylesheet, which loads after it: a new tile or button of that kind joins its lists there. Titles are Almendra
(`--title`), the rest Alegreya Sans (`--font`), both in `vendor/fonts/`, self-hosted, their `@font-face` in theme.css
(brought to size with `size-adjust`). The motion variables (`--dur-*`, `--ease-*`) time every
answer to an action, none idle, all instant with `prefers-reduced-motion`; `src/ui/motion.js` keeps a closing dialog
or bubble on screen, inert, while it sinks away. The mark, `icon.svg`, is the favicon, the top bars' moon and the
site's header.

## Rooms

A room's view (`/scenes/N/rooms/M`) is where a maker draws a room: its plan from above, its 3D view beside it, and a
side panel with its brushes, its size, its look and what's in it. The forms' whole form of the room is one click away
(the panel's "All its fields"), and the room's things keep their own forms in the panel and in the inspector.

- **The plan.** Each cell is drawn by its letter: a floor shaded by its height (deep teal low to sand high, on one scale
  across the room), a pit dark and hatched, a slope with chevrons uphill and stairs with their treads, water blue with
  its waves, a solid cell hatched, an exit framed in amber with its arrow; a cliff where a floor stands over the one
  beside it, the walls along the room's edge, its exit pads dashed, and the scene's doors on its sides in the 3D view's
  colours by kind. A piece is drawn as its footprint (its sizes, turned by its yaw), a thing as a small token of its
  kind, a spawn as a green arrow. The wheel zooms toward the pointer, a right drag pans (or Space and a drag, or a drag
  of the empty floor with Select), and F fits the room in the plan (buttons in its corner zoom and fit too). The status
  line says what's under the pointer in words ("Column 3, row 2: P, a floor 80 up", or a thing's name).
- **The tools**, each one's key in its tip: Select (V) chooses a piece, a thing or a spawn, shown in the inspector, and
  drags it to another cell (one step of the undo); Paint (B) paints the brush along a drag, one step a stroke;
  Rectangle (R); Fill (G), the patch of one letter under the click; Pick (I), the letter under the click becomes the
  brush. Piece puts one of the kit's pieces (columns, walls, arches, stairs, a statue, a fountain, trees, crystals, a table and the rest: `model.js`'s `PIECE_KINDS`) and Thing one
  of the format's things (`put.schema.json`'s kinds) where the next click is (Shift keeps putting), with defaults that
  check clean (a chest's and a switch's free flag, a sign's new message, a boss's first card...); Spawn puts a spawn.
  Delete (the toolbar's, or the key) takes the chosen one away, Q and E turn it by 45 degrees, the arrows nudge it,
  Escape stops what's begun, and 1 to 9 choose the brushes.
- **The brushes.** The legend is the palette: each letter with its colour, its words ("floor at 80", "pit", "slope
  north, 0 to 80", "water 120 deep", "exit: back") and how many cells have it; the solid `.` too, and a letter the cells
  use that the legend lacks, with a button to add it. Add a brush (a floor, a pit, a slope, stairs, water, an exit) at a
  free letter. The chosen one's small form: its letter (renamed through the cells too), its kind, its heights, a compass
  for its uphill, where an exit leads, its look and its walls' look, its floor's sound, and all its fields. Deleting a
  brush paints its cells with the most-used other one (Undo in its toast).
- **The room.** Its size edge by edge: a row or a column added or taken at any side, a new one a copy of the edge's,
  and everything kept where it is (a cell's pieces, things and spawns, and things by position; `at` moved for the
  north and west sides); its cell size, floor height, wall height, ceiling and kind, and keys the format doesn't know,
  kept and shown.
- **Its look.** The floor's, the walls' and the ceiling's: the kit's own, a plain colour or one of the kit's textures,
  each a swatch tinted by its colour (`preview.textures`), and the colour; a brush's own look the same way.
- **The 3D view.** `Room3D`, fed by `preview.scene` with the room alone or the whole scene (Room, Scene), first at once
  and then 450 ms after the edits stop, an answer for an older project dropped; while the scene can't be made (a mistake
  in it), the last one drawn stays, the mistake over it. A click in it chooses the thing, or marks the cell (another
  room's cell goes to that room); the chosen thing is marked in both. Plan, Both and 3D lay them out, side by side where
  the view is wide and one over the other where it isn't.
- **A box room.** Its box from above with its things, its edges dragged to size it (in tens, 120 to 6000 a side), its
  size, heights, ceiling and its floor's and walls' colours in the panel, and the 3D view.
- **Problems.** A problem in the room is ringed on the plan where it is: a cell's (makerkit names it "cell (c, r)"), a
  piece's, a thing's, a spawn's; those of the whole room are in a strip over the plan, each a click to its field. A
  problem's click into the room chooses its thing and centres it, marks its cell, or chooses its brush.

A piece's inspector (`/scenes/N/rooms/M/pieces/K`): what it is (another kind keeps the sizes it has too), each size in
plain words with a slider over its range and its default, its facing, its cell or its spot, its look (its kind's own or the room's
walls' unless it's given one; a second for a kind of two parts: a tree's leaves) and its shape's seed, and all its fields.

Painting stays on the plan's own canvas: a stroke is a draft the plan draws, given to the store once at its end, and
the check and the 3D view follow after the pause. On a room of 40 by 40 cells a draw of the plan takes about 4 ms (8
when its terrain is made again), and a stroke of 300 moves in headless Chromium had no task over 50 ms; the 3D view's
rebuild after the pause is its one long task (about 110 ms in Chromium's software WebGL).

| File | What it does |
| --- | --- |
| `src/rooms/index.js` | the view and the piece's inspector registered, and the part's CSS |
| `src/rooms/view.js` | `RoomView`: the toolbar, the plan, the 3D view and the side panel; the keys; the preview's refresh |
| `src/rooms/plan.js` | `Plan`: the plan's canvas and its gestures (paint, rectangle, fill, pick, select and move, put, pan and zoom, a box's edges) |
| `src/rooms/model.js` | the room's arithmetic, without the page: brushes in words, letters, strokes, rectangles and fills, edges added and taken, heights, a new thing's defaults |
| `src/rooms/panel.js` | the side panel: the brushes and the chosen one's form, the room's fields and its size by edges, its looks, its spawns |
| `src/rooms/look.js` | the texture swatches and `LookPicker`, with Ocarina of Time's floors and walls by dungeon (`ootLists.textures`, each drawn from the maker's own ROM, its mean colour without it) |
| `src/rooms/floors.js` | `material`: a look's texture as a pattern the plan's floors and walls are drawn with, in simple mode |
| `src/rooms/piece.js` | `PieceInspector` |
| `src/rooms/icons.js`, `rooms.css` | the tools' icons, and the look (`theme.css`'s variables, light and dark; the plan's own colours, dark in both) |
| `src/rooms/room3d.js` | `Room3D` (maker/README.md, "The 3D view") |

`tests/rooms.js`: each room of the rooms sample shown with its palette; a brush added and its height set; a stroke
painted (one step of the undo, undone and redone), a rectangle and a fill; a block put, dragged to another cell and
deleted; a pot put on a cell and chosen; a column and a row added at the west and north edges, everything kept in place,
and taken away again to the very room; a brush made a slope and turned by its compass; the 3D view drawn, a texture
chosen from its swatch and drawn again with it; a click in 3D choosing the pot; the edited sample checked with no error
and built; the puzzles sample's hall, a box room, sized by its east edge, checked and built. About 11 seconds.

## Simple mode: the room canvas

In simple mode (EASY.md) a room's view is `rooms-easy` (`src/rooms/easy.js`, registered at priority 20 while
`isSimple()`): a palette of pictures down the left, the plan as big as it fits, a small 3D view in its corner, and the
room's own settings behind its Room button. Advanced mode's room view (above) is as it was.

- **The palette** (`palette-view.js`). The categories down the left as pictures with their names (Ground, Scenery,
  Things, Enemies, Puzzles, and the other parts' Doors, People, Boss and Items), one with no parts not shown; the chosen
  one's parts as tiles (a picture, its name, a tip on hover), the recently used first (kept in the browser). A tile
  chosen is held, shown in a bar over the plan with its options and its ×; a click on the plan puts it and lets it go
  (Shift keeps it; Escape lets it go; so does a click on a part already there, which chooses that one). Its picture follows the pointer, red with the reason where it can't go (the
  part's `fits`: whatever stands in the room, a person, an item or the boss too, on a floor with nothing else there,
  `fitsThing`; a scenery piece on flat, dry floor; the start point off a way out, `fitsStart`); a part put is chosen,
  with its sound.
- **The ground** (a room on a grid; `ground.js`). Floor at 0 to 6 steps of 40, picked from a little staircase in the
  plan's colours; Raise and Lower by a step (a click or a drag); Pit; Water, shallow or deep; Stairs and Slope uphill
  the way the drag goes (the bar's Turn for a click), from the floor behind to the floor ahead; Wall; Exit, a way out
  on the floor as it is (its height and look kept), leading where the bar's Leads says: back where Link came in (the
  default, `"back"`), another dungeon of the project's (its first start point) or a place of the game's (its entrance's
  first spawn), the hover line saying which ("A way out, to South Clock Town"); only on flat, dry floor, and never
  under a start point or a scenery piece nor on the floor in front of a door (rooms.py's rules: each refused square
  said in a toast); the Eraser takes away a part it passes over, and makes a cell with none the room's floor again.
  The letters are made and reused out of sight (a floor's look kept), unused ones dropped (a way out's too), and the
  room grows taller when a floor comes too near its top; a stroke is one step of the undo. A box room is one flat
  floor: only the Eraser, and its edges.
- **The parts** (`easy-parts.js`, on `palette.js` like every part's). Things: chest, pot, crate, sign, pickup, crystal
  (the general thing: a glowing crystal that spins or bobs, whose touch can heal Link, hurt him or give him Rupees);
  Enemies: one for each enemy the format has; Scenery (rooms on a grid): column, broken column, stone block, ruined
  wall, arch, steps, spire, hut; Puzzles: switch, torch and push block (only there: each is something a maker connects
  to what it opens, as its tip says) and the rule. Each starts from `model.js`'s defaults, so it checks clean.
- **On the plan.** A part is its picture on a light disc (scaled with the zoom, 22 to 60 pixels; the chosen one ringed,
  its facing a notch), a scenery piece its footprint with its picture; heights are the plan's colours, a cell's steps
  shown only under the pointer, and the hover line says what's there in words. Drag a part to move it (one step of the
  undo), only where it could be put (`fitsMove`: red with the reason as it's dragged, said in a toast if it's let go
  there); Q and E turn it, the arrows nudge it, Delete takes it away (its toast has Undo). Drag the pill on a side of
  the room to make it bigger or smaller; a side that meets another room stays where it is, and none moves into or too
  near one (`rooms.py`'s rules), the reason said in red. The wheel zooms, a right drag pans, F and the foot's
  buttons fit.
- **Copies** (`copies.js`). The bubble's Copy, or Ctrl+D, puts another just like the chosen part in the hand, for the
  next click (Shift keeps it); Ctrl+C keeps one through a change of room, and Ctrl+V takes it in hand there. It has every
  setting of the first but flags of its own (the next the dungeon has free, so opening one chest never empties another)
  and words of its own (a sign's message copied under a new name). Scenery is copied too; a boss, a rule, a start point
  and a door aren't.
- **The foot.** A band along the plan's bottom: **From above** and **In 3D**, the zoom's buttons (and 3D, while the peek
  is hidden), the hover line, and the hint at its right. The toasts show on the hover line (its `data-toast-home`), the newest alone, so they cover
  neither the hint nor the room. A fit (a room opened, the window sized, F) draws the room clear of the foot, the Room
  button and the 3D peek (`plan.keepOff` and `keepClear`: the biggest it fits in the free space between them), so none
  of them covers a part until the maker zooms or pans. Words drawn on the plan (why a part can't go somewhere, a
  room's size as it's dragged) stay on it, above the foot.
- **The 3D peek.** `Room3D`, as in advanced mode, in the plan's corner (the room fitted clear of it); In 3D or its ⇄
  swaps the two, × hides it and 3D shows it again. A click in it chooses the part (a scenery piece by its own faces, not
  the box round them); a rule, or a part with no body, stands there as its picture on a plate (`setPictures`).
- **Building in 3D** (`build3d.js`). Big, the 3D view is built in as the plan is, with the plan's own gestures: a part
  put, a tool's stroke, a drag, the eraser, each at the square of the floor under the pointer (`Room3D`'s `floorAt`: the
  floor at its height, not the ground plane), by the same `fits` and words, one step of the undo each. `Builder` shows the
  gesture there (the squares at the heights they'll have, the part in hand standing where it would go, the reason by the
  pointer where it can't). `Stage3D` answers the room's overlays as the plan does (`toScreen`, `clearOf`, `addLayer`...),
  so the bubble, the lines between what's connected and the hints stand on it too. A right drag turns the view.
- **The Room button.** Its name (as the maker reads it everywhere: "Room 1" for `room1`, kept as it is unless it's
  changed; the doors and starts that name the room follow), its style, its size side by side (− and +), a ceiling or the
  open sky, and the floor's, walls' and ceiling's looks as swatches (a box room's colours); its popover scrolls above the
  foot, and Escape or a click away closes it.
- **Styles** (`styles.js`, `style-picker.js`). A room's floor, walls, ceiling and song chosen as one: places of Majora's
  Mask and Ocarina of Time's dungeons (their own surfaces, by the names of `makerkit/game_textures.py`) and a few of our
  own textures. One is written as if each surface had been picked by hand, one step of the undo; its song goes with it
  where the room is its dungeon's only one, or the dungeon has none; and a button gives every room of the dungeon this
  one's look. A new dungeon's room starts in one, and a new room beside another in that one's (`app/outline.js`).
- **Problems** in simple mode are marked on the plan by another part's overlay (`overlays.js`, which the plan keeps
  drawing over it as it pans and zooms); the room's problem strip is advanced mode's.

The pictures are `src/rooms/art.js`'s (SVG, 48 by 48, in `ui/art.js`'s registry: `ground:*`, `tool:eraser`,
`piece:*`, the things by kind, `enemy:*`, `cat:*`), drawn on the plan's canvas from `artSvg` (`pictures.js`).

| File | What it does |
| --- | --- |
| `src/rooms/easy.js` | `EasyRoomView`: the palette, the plan, the bar of what's held, the zoom, the 3D peek and the Room button; the keys; the rule for a side |
| `src/rooms/palette-view.js` | the palette: the categories, the tiles (recently used first), the tips |
| `src/rooms/easy-parts.js` | the categories, and the room's parts (things, enemies, scenery, puzzles) with their fits and words |
| `src/rooms/build3d.js` | building in the big 3D view: the hand there (`Builder`), and the view as the overlays' plan (`Stage3D`) |
| `src/rooms/copies.js` | a part copied, with flags and words of its own |
| `src/rooms/styles.js`, `style-picker.js` | the rooms' ready styles, and their picker |
| `src/rooms/ground.js` | the ground tools without the page: a stroke's cells, letters and heights, and their words |
| `src/rooms/art.js`, `pictures.js` | the pictures, and each as an image the plan draws |

`tests/easy-exit.js`, by the mouse in the rooms sample's entry: the Exit tile among the ground tools; a way out painted
on two squares, back where Link came in (one undo step, its words on hover, no letter), on a floor two steps up (its
height kept), and to a place of the game's from Leads; refused over a pit, under the start point and a column and in
front of a door, each with its reason; erased, its letter dropped; checked with no error and built. About 10 seconds.

`tests/easy-make.js`, in simple mode by the mouse: the rooms sample's palette (its categories, every tile a picture with
its name, the ground tools first, a tip); floor painted two steps up (its cells and legend, one step of the undo, its
words under the pointer, no letter shown); a cell raised twice and lowered; a pit and deep water; stairs dragged uphill,
a wall, the eraser; a chest and a keese put, the chest dragged (one step of the undo) and turned, the keese deleted and
brought back by its toast's Undo; Shift keeping a pot, a pot refused over the pit with its reason, Escape; a pot
dragged over the pit refused (red as it goes, a toast when let go), and a person refused there too; a spire in hand put
down by a click on a pot, then put;
the room made a row bigger by its south side, its east side (meeting the gallery) refused; the 3D peek drawn, the chest
chosen in it, swapped and hidden; the Room button's name, open sky and a floor texture; a crystal put and made to heal
and bob from its bubble; the edited sample checked with no error and built. About 15 seconds.

`tests/easy-build3d.js`, by the mouse and the keys in a blank dungeon: its room in the game's own look with its song, and
the Woodfall style over it; in the big 3D view a chest put and dragged, a stroke raised and the eraser, each one step of
the undo; a chest copied by its bubble in 3D and pasted into a second room, a sign copied with Ctrl+D, each with a flag or
words of its own; one room's style on every room; checked with no error and built. About 20 seconds.

## The scene's map, the game's places and the start (`src/map/`)

**A scene** (`/scenes/N`) shows its header (its title card, a message of the project's chosen, added or edited in
place and shown in the game's box; its kind; its music, one of the game's songs; the sky) and its map: the rooms from
above at their `at`, a grid room by its cells (shaded by height; pits and exits hatched, water, stairs and slopes as
chevrons) and a box room by its box, each named, with what's in them as small marks (things, pieces, exits, keys); the
ways between rooms by kind (door, shutter, boss door, hall, opening) where makerkit puts them, each lock a badge (a key,
a switch flag, a room to clear); the spawns as green arrows. The game's space is drawn on a dark ground in both themes,
as the picker and the 3D view draw it.

- A room dragged moves by whole cells (a box room by 20), its ways with it: a way in the middle of its wall stays in the
  middle, one at a spot moves with the room and is kept on the wall the two rooms still share. One step of the undo.
- A way is dragged along its wall, a spawn to another cell. A click chooses (the inspector), a double click opens a
  room's view; the arrows move the chosen room a cell, Delete deletes the chosen way or spawn; the wheel, + and -, a
  drag on the ground and F zoom, pan and fit.
- "Add a room": a 4 by 4 grid room beside the chosen one (the first side free that shares a wall, at its floor's
  height), joined to it by a door. "Add a way": a click on one room, then on one touching it: a door on the longest wall
  they share, clear of the other ways (rooms that don't touch are told so). "Add a spawn": a click on a room's floor.
- The check's problems are on the map (a ring on a way or a spawn, a badge on a room's name) and listed under it, a
  click going to each: two rooms touching with no way between them, a way where its rooms don't meet.
- Beside the map: the keys (each small key, a chest or a pickup, and the doors locked by a key with their switch flags;
  the boss key and the boss doors; a lock with no key, a key with no lock, a boss door with no boss key and two locks
  on one switch flag said in words: makerkit doesn't count keys, the editor does); the ways; the spawns (and what leads
  to each: the start, places, exits) and the exits.
- 3D: the whole scene (`Room3D` with `room` null, from `kit.call("preview.scene", project, i)`), a click on a thing
  choosing it.

The inspectors: a way (`/scenes/N/doors/K`: its kind, its two rooms, the one behind it and the one it faces, where on
the wall, its lock in plain words as its kind allows, a hall's or an opening's gap); a spawn (its room, cell or spot,
its facing, how Link comes in, its name; a spawn deleted, the ways that named it are mended and said); a room chosen on
the map (what it is, Open, "Add a room beside it", a cell's nudge, its ways and the rooms it touches, each with "Add a
way" where there's none). Each has its whole form a click away.

**The places** (`/places`, `/places/N`): what a place is (a door into the project, something put in, something left
out, an exit sent elsewhere, grotto holes; `places.schema.json`'s `what`, each with the fields it needs); the game's
scene in words, found by a search (`gameroom.scenes`), and its room; the room from above (`GameRoomPicker`, read from
the maker's ROM) to click its spot and drag its facing, the project's other places in that room shown as rings; where a
door leads (a scene of the project's and its spawn, or any entrance by the forms' picker) and its way back; what an add
puts in. With no ROM it says so and offers the top bar's ROM button. **The project** (the route `""`): its name,
what it is, and its start, a spawn of the project's most often (the forms' entrance picker), with what the choice
means and the spawn shown on its scene's map.

| File | What it does |
| --- | --- |
| `index.js` | the views (a scene, the places, a place, the project) and the inspectors (a way, a spawn, a room), at 10 |
| `geometry.js` | `makerkit/rooms.py` in JavaScript: a room's plan, where two rooms meet, where a way stands (the spots and yaws of `preview.py` for every sample's way), a drag's snap and its ways' new `at`, a new way's spot, a room beside another, spawns, contents, keys and locks, what leads into a scene |
| `actions.js` | the maker's edits, one step of the undo each |
| `plan.js` | the map (SVG): rooms, marks, ways, spawns, the drags and the keys; `mapView` on its box for the tests |
| `scene.js` | the scene's view: the header, Map and 3D, the panels |
| `inspectors.js`, `places.js`, `start.js`, `map.css` | the inspectors, the places, the project's start, the look |

`tests/map.js` drives it by the mouse: the rooms sample's six rooms and five ways; its keys panel; a room dragged a cell
(its `at`, its ways following, one undo step); a room added beside the lair, its door deleted (the check's problem on
the map) and a way drawn again with "Add a way", locked by a key (the panel says there's no key, then that there is); a
spawn dragged; the music changed; the scene in 3D; the core sample's place in South Clock Town, moved by a click on
a floor (its y the floor's) and turned by a drag; a new place put in North Clock Town; the start changed; both projects
checked clean and built. It takes about 12 seconds, and waits 15 more for its last toast to go.

## Puzzles and people

The things put in a room (`/scenes/S/rooms/R/put/K`) each have an inspector that says, in a sentence first, what the
thing does in the game ("A small chest holding Blue Rupee (5). It appears as the room is cleared; opened, chest flag 2
remembers it for the cycle."), then its fields in plain words; the format's whole form stays a click away under
"Every field, as the format has it". The kinds: chest (its size, what's in it from the game's items a chest holds or
the project's own, those also by their pictures beside the list, `OwnItems`, the flag that remembers it's opened, whether it's there from the start or appears on a flag or when the room's cleared,
falling in), pot and crate (the drop, the flag that keeps it taken), torch (lit, unlit, lit by a flag, or lighting
one), block (its size and strength, gone or appearing on a flag), switch (which flag it sets, whether it stays down,
toggles or is held down, big for a Goron's pound), enemy (each as a card saying what it's like, its kind, how many of
it the room has with one more added beside it or this one taken out, and that the game keeps a cleared room's enemies
beaten for the cycle), pickup, thing (its look, its motion, what touching it does, the flag it needs), actor, sign
(its message written in place with the game's preview, or its talk), event and person. Bosses (`boss`) and the
project's own items put in a room (`item`) are other parts': they keep the form.

A flag is picked from the project's flags (kept, or for the cycle) and the scene's switch, chest and collectible
flags, each named with what uses it ("switch flag 4: the chest in switches appears when it's set"), or made on the
spot: a new project flag named there, or the scene's first free number. A field that shares its flag with another
thing says so.

**An event** reads as a sentence in three parts: "When" (all of, or any one of, up to four flags set; the room's
enemies all beaten; Link standing in an area dragged on a small plan of the room from above; held so many seconds),
"Then" (set a flag, clear it, or none; wired in one click to a shutter, a chest, a torch, a block or a thing of the
scene, which then waits on that flag; the solved chime; the camera looking at a spot picked on the plan, for so many
seconds) and "How often" (once, or every time it comes to hold again). "Another event in this room" puts a new one by
it and chooses it.

**A person** opens in the middle when chosen in the tree (its inspector is the same editor, narrower): their look (the
game's people, each by name in words), what they say (a talk of their own, one of the project's, or nothing; its first
box shown, "Show the talk" opening it, "Share it" making it one of the project's talks), their hours as a timeline of
the three days from 6:00 to 6:00 (night shaded) whose stretches are dragged to move and by their ends to resize, one
step of the undo each, a stretch across 6:00 drawn in two pieces; each stretch says where they are then (where
they're put, a spot, or a walk of up to four points picked on the room's plan) and the flag it needs; and their shop:
its stock (the items a person can sell, the game's and the project's, each price and its three-choice box) and the
counter's own boxes.

**A talk** (`/talks/NAME`, or a person's or sign's own at `.../put/K/talk`) opens as a tree read from the top: each
line in the game's black box and colours (clicked, its message is written in place with `MessageEditor` and its
preview; its link opens the message's own view), a question's choices as ways each headed by its words (typed there,
into the message), a flag's branch as "while it's set" and "while it isn't", Rupees taken as "if he has them" and "if
he's short", and what the talk does on its way (items and Rupees given, Link healed, flags set and cleared, also as a
line's own actions before its box). Where a branch's ways meet again the talk goes on below it; a line reached again is
"goes back to ..., above", and lines nothing leads to are listed apart. A "+" between two lines adds a line, a
question, a flag branch, a payment, a gift, a flag set or cleared, or (at an end) the shop; a line moves up or down
past its neighbour (with all a branch holds), and is taken out with the talk joined round it (a branch with its ways,
or keeping one way's lines). A third choice is offered only while the question's box has room for it.

Files: `src/people/index.js` (the registrations and `people.css`), `things.js` (the room things' inspectors),
`event.js`, `person.js`, `talk.js` (the views), `talkops.js` (a talk's tree and its changes, pure functions of the
list), `hours.js` (the timeline), `plan.js` (the room from above), `flags.js` (flags: their uses and the picker),
`common.js` (the frame, a line, a row of choices, an item and a message picked), `words.js` (the game's items,
enemies and looks in words).

The test, `tests/people.js`: in the puzzles sample each kind's inspector shown, a chest's item, an enemy's kind and
count, a switch's flag (a new free one) changed through them, an event's condition and action changed and a new event
added; in the people sample a person's look changed, a stretch of their hours dragged and resized, a shop's price
changed, a talk's line written in place (its preview there), a question added with a third choice and a line in its
way, a flag branch added, a line moved and one taken out; each edited project checks with no error and builds.

## The enemies

Both games' (maker/README.md, "Puzzles and dungeons" and "Ocarina of Time's creatures"): the palette's Enemies has Majora's
Mask's and, under a heading of their own, Ocarina of Time's, each drawn as its actor draws it. `src/people/enemies.js` is
the list of them all, by makerkit's names: each one's name, what it's like in a line, its kinds, and which live in water
or cling to a wall; `src/models/stand.js` and `ocarina.js` which model each kind is, at what size, height and pose.
`src/people/foes.js` makes one enemy into another (`enemyAs`), with what the new one can't be without: a white or a big
green Bubble gets a path to fly along, a Skullwalltula a wall, and either loses it as something else. In a bubble and in
the inspector whose enemies to choose from is chosen first.

The test, `tests/ocarina-creatures.js`, by the mouse: the two headings; one put on the floor, one in a pool and nowhere
else, one on the wall the pointer's nearest; an enemy changed for the other game's; a Bubble's path, its stops dragged
and one added, there only while it's a kind that flies along one. `tests/test_game_models.py` holds the list and its
models against makerkit's.

## The game's models

`src/models/`: any of the game's models as a thing or a person's look (maker/README.md, "The game's models"), chosen by
its picture. In simple mode the palette's **Models** opens on its kinds as tiles; one opens its models, a search finds
any by its name, and "Loose pieces too" adds the parts others are made of. A tile is held and put like any part, at a
size that fits the room and solid as its kind usually is. Its bubble has what it is (and Change), its size, how it
moves, walking into it and touching it, then two folds, "How it looks" (what it's doing, how fast, its face, its
colours) and "More it can do" (hitting it, how high, when it's there). A person's view has "Anyone else" beside the
eight looks. Advanced mode's inspectors have every key.

| File | What it does |
| --- | --- |
| `catalog.js` | the manifest's list: the groups, a search, a model's animations, its usual size and solidity, its picture's name (`modelArt`, `personArt`) |
| `shelf.js` | models read by the worker (`models.model`), newest asked first, the last ninety kept; `bodyOf`, a thing's body at the world's size |
| `mesh.js` | an answer as three.js meshes; `aim`, the side a picture's taken from |
| `pictures.js` | the pictures: `model:ID` and every name in `icons.js` as art names, each drawn once when a tile of it is on the screen; until there's a ROM, or with no WebGL, the editor's own drawings |
| `icons.js` | which model, or a part of one, each tool, part, enemy, item, lock and mark is drawn as, how it's turned and posed (names only: nothing of the game's) |
| `stand.js` | what each thing in a room stands as (`standOf`), the enemies and the eight looks among them |
| `picker.js` | the shelf, the palette's panel, and `chooseModel()`, the dialog |
| `settings.js` | the bubble's rows, `Looks`, `PersonLooks`, `setModel` |
| `index.js`, `art.js`, `models.css` | the category, a palette part for any `model:ID`, the 3D view's bodies (`setBodies`); the kinds' drawings; the styles (`md-`) |

`Room3D` asks nothing of this part itself: `setBodies({of, make, ready, onReady})` gives it the bodies, and a marker's box
stays until its body has come. Pictures and bodies are the ROM's, kept in memory only. The test is `tests/models.js`.

**Two games.** `catalog.js`'s `GAMES`: Majora's Mask's models and Ocarina of Time's (`oot:` ids; maker/README.md, "Ocarina
of Time's models"), a switch at the head of the picker and the panel. Ocarina's side asks for the maker's own copy of it
until there is one (`app/rom.js`'s `oot`, kept in the browser as `oot`, beside `rom`); the check is made again when it
comes or goes. Build says when a dungeon needs it (`easy/build.js`'s `NeedsOcarina`). The test is `tests/ocarina.js`
(with `MOD_OOT_ROM`).

## The opening

Each time the editor opens, in either mode, it asks for the maker's copies of the games before anything else (the owner's
decision, Dec 26: maker/HANDOFF.md): the rooms, the creatures, the people, the pictures and the sounds all come from
them. `src/main.js` draws `Opening` (`src/app/opening.js`) while makerkit loads behind it, and the mode's own screen once
it's answered.

- **Two slots** (`Copies`, `src/app/copies.js`): Majora's Mask, which what's made is built into, and Ocarina of Time,
  which adds its dungeons, creatures and people. Each says how it is in words (not chosen yet, being checked, ready with
  its file's name, or why a file won't do) and has a button to choose one. Both files can be dropped anywhere on the
  window at once: a file goes where its header says it belongs (`chooseRom`, `src/app/rom.js`).
- **The ones this browser has from before** are in place already, their names found before makerkit is there
  (`findKept`) and the copies themselves checked again once it is (`restoreRom`). So one press goes on: **Start making**
  has the focus, and Enter does it. The slots' pictures are the games' own from the first moment too: the few drawn from
  the copies on the last visit are kept beside them (`src/models/first.js`).
- **Skip: use simple drawings instead** goes on without either for this visit (`skipRoms`): the editor's own look and its
  own drawings throughout, and nothing of the games' read. What's kept stays kept: the next visit has it ready, and in
  this one **Use them** takes it up again (`useKept`), in the menu's Your copies of the games or wherever something needs
  a copy (`askForCopy`).
- **Your copies of the games**, in the menu, has the same slots with **Forget it** on each: the copy goes from this
  browser, and the menus' files and the pictures made from it with it.

`?opening=0` in the address leaves the opening out: `url` and `simpleUrl` have it, for the parts' tests, and `openUrl`
hasn't. The test is `tests/opening.js`, in a browser of its own: a first visit with nothing to go on with but Skip, a file
that's no copy of the game refused in words, both copies dropped at once and the page dressed as their game, Enter going
on to the welcome; a second visit asked again with the kept ones ready before makerkit is, and one press back to the
project as it was left; Skip (the editor's own drawings, nothing of the games' read, the kept copies still kept and taken
up again from the menu); and a copy forgotten asked for as on a first visit.

## The game's look

`src/look/`: once the maker's own copy of Majora's Mask is chosen, the whole editor wears that game's own menus, drawn
in the page from the copy (the owner's decision, Dec 23: maker/HANDOFF.md): the pause screen's stone round every page,
its name plates for buttons (A's blue to go on, C's yellow for Build), what's equipped's outline round every slot, the
cursor's four dots going round what's chosen, the message box for notes and for what people say, the hearts and the
magic meter, the message letters for every word, the items' icons, and the menus' sounds. The menu's "The menus' look"
(advanced: under ROM ready) changes it to Ocarina of Time's, where there's a copy of that, or to the editor's own
("Plain"), which is also what shows until a copy is chosen, after the opening's Skip, and on the site's other pages. It sits over `ui/theme.css`,
never in place of it: a part still takes everything from theme.css's variables, and must look right in both.

| File | What it does |
| --- | --- |
| `numbers.js` | made by `maker/make_look.py` from the two decomps' lists, never by hand: where each game keeps each picture, its letters and its sound program; numbers only |
| `rom.js` | the few files of the ROM the menus need, unpacked in the page (before makerkit is there) |
| `pix.js` | the console's picture formats onto canvases, and what's done with one: tinted as the game tints it, joined, tiled |
| `font.js` | the message letters' dots traced into a TrueType face, one of two weights |
| `dress.js` | the pictures put together: `game.css`'s `--g-` variables |
| `ground.js` | the ground tools' drawings laid with a dungeon's own floor and wall |
| `icons.js` | which of a game's pictures stands for each of the editor's icons, in both games |
| `sound.js` | the menus' sounds: the sound program's own lines and samples, read into notes that `ui/sfx.js` plays |
| `look.js` | what's worn: `wearFrom` (a copy chosen), `takeOff` (forgotten, or skipped for this visit), `setLook`, `useLook`, `restoreLook` (the next visit's, before the first screen) |
| `game.css` | the look itself, every rule under `:root[data-look]`, by game and by `data-shade` (light or dark) |

Nothing drawn or read here leaves the browser: the menus' files are kept in its own store beside the ROM (`look:mm`,
`look:oot`) and go when the copy is forgotten; the pictures are made again each visit. A new icon of the editor's gets
its drawing (`registerArt`) and its line in `icons.js`; a new kind of button joins `game.css`'s list of plates. A canvas
writes in `canvasFont()`. The test is `tests/look.js`.

## The boss, items and text

The part's views, registered in `src/boss/index.js` (priority 10), each with the shell's form of the whole thing one
click away at its foot ("Every field, as the project's format has it"). Its files: `boss.js` (the boss), `cards.js` (a
card, its timeline, the cards side by side), `items.js`, `text.js`, `flags.js`, `common.js` (makerkit's tables for
them, the kinds' glyphs, a stepper, a slider, a choice, and a list of uses as links) and `boss.css` (its look, from
theme.css's variables; the cards' kinds and the fight's phases have colours of their own, light and dark).

- **The boss** (a room's `{"kind": "boss"}`): its inspector, beside its room when it's chosen there, and its view,
  when its inspector's Open gives it the middle (`#/scenes/0/rooms/1/put/0`): the same editor, laid out for the room it
  has. At its top its health, full to beaten, cut where each phase begins (a mark for each blow). Its look: the seven
  looks as tiles, each its name, what it is and what its object costs in the room's object space (the manifest's
  sizes); its size and its health (blows) on sliders; its title card (a message of the project's, chosen or written
  there, its words edited in place and its preview in the game's title card, `MessagePreview`); its music (the song
  picker). Its phases, one to four: each from a share of its health (a slider, under the phase before's), its cards
  dealt in turn or shuffled, its pause between cards (in seconds) and its walk; and its deck, cards side by side, each
  its kind's colour and glyph, its name (a link to the card), a weight stepper and its share of the deck ("2 in 6:
  33%", "once a round, in turn"), moved earlier or later or taken out; a card added from the project's cards, or a new
  card of a kind made there and then (one step). What its fight refuses (healing, magic refills, masks, explosives) as
  four toggles in words; when it's beaten: the flag it sets, a heart container until its flag, and its blue warp (none,
  back where Link came in, a spawn of a project scene, an entrance of the game's).
- **A card** (`#/cards/NAME`): its face; its kind as five tiles in words (a charge, a slam, a volley, a summon, a
  grab); one deal of it as a timeline (its wind-up, its attack, its rest, over a scale of seconds, timed as
  `z_boss_maker.c` times it); its kind's numbers on sliders with their ranges and what each value means ("a heart off
  Link a blow", "1.5 seconds of its tell before it strikes", "700 units, about 18 steps"), a grab's finish, a summon's
  enemy; its own weight; and the bosses that deal it, in which phases, each a link. Another kind keeps the numbers the
  new kind has (in its range) and leaves out the rest. `#/cards` shows the project's cards side by side.
- **An item** (`#/items/N`): its name and id; its icon in `IconPainter` (keyed by the item's pointer: a stroke is one
  step), or one of the game's icons by name; what it does as thirteen tiles in words, with the use's numbers (a heal's in
  hearts, a shot's damage, speed and reach, its streak's colour, a mask's power) and whether it's used up (another use
  drops what the new one doesn't take and gives what it needs, a flag item a new flag where the project has none, the
  same step); its rule in a boss's fight and the bosses whose fights refuse what it does; where Link gets it (its
  pickups, a shop, a talk's give, a place that needs it); its box as it's held up, with its preview.
- **The text** (`#/text`): every message, found by name or words: its first line, its boxes, its box in words (the box
  makerkit gives it, `messageBox`), what uses it (a link to the first, and how many more) and its problems (the check's
  and the layout's). **A message** (`#/text/NAME`): `MessageEditor` in that box (a title card's box offered to no
  other), the check's other problems, the message shown after it, and everything that names it, each a link.
- **The flags** (`#/flags`): each flag, its name typed in place (a rename, every use following), kept or for the cycle,
  and where it's set and where it's read, each a link; how many of the runtime's kept and cycle flags it uses; a new
  one; a delete refused while anything uses it; and any name used as a flag that isn't one of the project's, with a
  button that makes it one.

In simple mode an item's page is `src/items/easy.js`, the same in plain words, and the palette's Items has thirteen
ready-made ones beside the project's own (`src/items/ready.js`: a boomerang, a hammer, a ring of fire...): laid in a
room, one becomes an item of the project's, once, to change like any other. Its picture and what flies are Ocarina of
Time's where the maker has that game. `src/items/oot.js` is the list of that game's item pictures under the painter
(`oot_icons.icons` and `.picture`), and what draws one wherever an item's picture is shown (`itemPicture`).

The numbers' menus and ranges are makerkit's, never copied: `parts.boss.tables` and `parts.items.tables` (app calls)
answer the boss part's `LOOKS`, `CARD_LIMITS`, the deck's most and a card's blow in frames, and the items part's uses,
powers, ranges and the game's icons. Where a thing is named is `src/refs.js`: `uses(project)` walks the project with
its format (`forms/schema.js`), each field of common.schema.json's `message`, `flag` and `item` kinds, a `talk` that's a
name, a boss phase's card and an item's `about` that names a message, with each use's role (a flag set, cleared or
read; an item lying, sold, given or needed) and its field's words; `renameRef(kind, from, to)` renames a message, a
talk, a card or a flag and every use in one `store.batch`, and the shell's rename in a view's head (`KeyEdit`) calls it
through `renameKey`. Round 1's `MessageEditor` and `IconPainter` read the theme's colours, light and dark, wherever
they're shown (in these views `src/boss/boss.css` gives their panels the surface's colour).

The tests: `tests/items-ready.js`, the ready-made items laid, one changed, and a picture of Ocarina's chosen (with
`MOD_OOT_ROM`); and `tests/boss.js`, `tests/items.js` and `tests/text.js` (run by `test-editor.js`): in the boss sample, the
boss's inspector beside its room, its look changed, a card added to its first phase, a card's weight changed in its
shuffled phase and the shares following ("1 in 5" to "2 in 6"), a phase added (from half the last), its view; a card's
damage and speed changed and its timeline following (2.7 to 1.8 seconds of attack); a card, a message, a flag and (in
the people sample) a talk renamed, every use following, each one step of the undo; an unused flag deleted and one in
use refused; in the items sample, a stroke of the pencil on the berry's icon (one step), its use made magic then a
shot (the amount and the damage following), the vault's chest of the berry in its inspector (the project's items by
their pictures, the berry's marked) holding the wand once its picture's clicked, and a flag item made where the project
has no flag; in the people sample,
the text's list, a message typed in its view (one step) with its preview, a line too wide marked at its own line (and
by makerkit's check), mended, and renamed with the talks that say it. Each edited project checks clean and builds
(`kit.build` answers ok).

## The game's own fights

The games' own bosses in a room (maker/README.md, "The game's own fights"): a `{"kind": "boss", "fight": "odolwa"}` is
Majora's Mask's, an `"oot_gohma"` Ocarina of Time's (under a heading of their own in the palette), and there's nothing
of its body, its attacks or its health to choose. What there is, the
manifest says (`fighters.json`'s `fights`, makerkit's `fights.table()`): its name and words, its picture and size, what
Link needs and what helps, its kinds, whether it has stands and may send Link away. All of it is in `src/boss/`:

- `fights.js`, its parts of the palette ("The game's big bosses, fought as in the game" and "Its small bosses, the
  same", over the maker's own; a big one comes with a heart container and a way out as its reward) and what's done with
  one, each one step of the undo: `makeGame` and `makeOwn` (the game's, or one of the maker's own with the same body,
  its cards made with it and gone with it), and `bringRoom`: its own room read from the maker's ROM
  (`kit.call("temple.own_room", fight)`, under half a second), put in as a scene of its own with the boss, his rules and
  his reward in it; a way out to it where he stood (the nearest square that can have one: `wayFrom`); and what waited for
  the room he left cut, when nobody's left in it to beat. Its toast's Undo goes back to him;
- `fight-page.js`, its page: `FightSimple` in simple mode, `FightEditor` in advanced (its inspector and its view, with
  `WhoseFight`, the list that chooses between the games' own and one of the maker's). What the check says of its
  room in plain words, and **Bring in its own room**; which of its kinds; its stands; a switch for each thing Link needs
  or that helps, which has him begin with it (`src/app/link.js`), saying where he'd have it from now; where he's sent;
- `ends.js`, what the fight refuses and what it leaves, the same for a boss of the maker's own;
- `stands.js`, a Wizrobe's stands. They're dragged in the room, numbered (`src/wires/path.js`, which draws what goes along
  a path the same way): four to seven, on floor, never one on another. His bubble (`src/wires/fight-body.js`) adds one.

The test, `tests/fights.js`, by the mouse: every fight's tile; Odolwa put in an arena that's small for him, his own room
brought in as one step and undone from its toast; Goht's fire arrows switched on with their bow and their magic, and
taken away; a Wizrobe's stands dragged, added, refused on one another and taken away, a fight of the maker's own made of
him and given back; a pirate leader's kind and where she sends Link; and whose fight it is in advanced mode.

## What Link begins with

The project's `"link"` (maker/README.md, "What Link begins with") is one page, `src/app/link.js`'s `LinkPick`: a dialog in
simple mode (from **Your project**, from the start point's bubble and from a fight's page) and a fold of the Project view
in advanced. His hearts and Rupees on sliders, his sword, shield, things, masks and the project's own items as pictures
(the game's own menu's, `has:<name>`, look/icons.js), his bottles, his songs, and what's on his C buttons as selects;
**As in a new file** and **With everything**. It writes only what isn't a new file's (nothing at all for one that is),
and never what can't be: a thing brings what it's no use without (a fire arrow the bow and a magic meter), the bow takes
its arrows with it, a button lets go of what he no longer has, and his Rupees fit his wallet. `linkWords` is it in a line,
`gives(project)` everything he may come to have and how, as makerkit's `link.gives` has it. The menus and ranges are the
manifest's (`fighters.json`'s `link`). The test is `tests/link.js`.

## Simple mode: the frame

What a maker sees around the room in simple mode (EASY.md), and the way in. `src/main.js` renders `EasyApp`
(`src/easy/app.js`) while the mode is simple and today's `App` while it's advanced, and follows `setMode` at once on the
same route; advanced mode's top bar has **Simple mode**, and simple mode's menu has **Advanced mode** ("every field, for
experts"). Simple mode has no tree, no inspector column and no Problems panel: the middle is `viewFor(route)` (a simple
view at 20 where a part has one, today's view where none has), and the address `#/` lands on the first room of the
first dungeon, never on the project's form.

- **The top bar**: the menu, in four groups (New, Open, Save, Save as, Save as a ROM; Examples, The games' dungeons, Take
  the tour; Your project, Your copies of the games, with a dot for whether Majora's Mask is in, Controls; Advanced mode,
  Light or dark, The menus' look where there's a copy, Sound), each line its picture on a tile, its name and a few words,
  Save's and Save as's keys on the right; the arrow keys move through it, Escape shuts it and gives the focus back. The project's name, typed in place; Undo and Redo, big, with a sound; **Map**, the
  dungeon's map (`#/scenes/N`), which on the map turns into the way back to the room you were in (a person's, the
  boss's, an item's and the words' views have their own way back, so there it stays Map: one way back, never two);
  **Cutscenes**, the project's cutscenes (`#/cutscenes`, below, "Cutscenes"), lit while one is open; the hints light;
  the speaker; Help; Play; Build. The right-hand group never squeezes its buttons: where the bar is short, the name
  gives way first, and under 1120 pixels the buttons keep their pictures and tips and lose their words.
- **The hints light** (`hints.js`): "All good", or "2 hints" in amber (worth a look) or red (to fix before Build). Its
  list says each in plain words, from a table of makerkit's codes (`TABLE`, `METER`) that names the rooms, doors and
  things by their names; a code the table lacks says makerkit's own message with its ids and pointers taken out. A click
  goes to what it's about: a room's thing in its room, marked; a door on the map; where Link starts in the project's
  dialog.
- **The room strip** (`strip.js`, `roompic.js`): a tile for each room of the dungeon, drawn from above (its floor
  coloured by height, its pits, water and exits, its pieces, things and start points), its name and how full it is (the
  meter's readings from what an empty room uses, their `empty`: 0% with nothing in it, amber past 75%, where the check
  warns, red over; "This room is 14% full."); the room you're in lit; a click goes there. In a short window (820
  pixels tall or less: 1280 by 720) the strip lies down, each tile's picture beside its name and bar, so the room keeps
  the height (68 pixels of strip, not 124). **+ Room** adds a room beside this one joined to it by a door (the map's
  `addRoomBeside`), with a toast to undo it ("Added a room beside Entry, joined to it by a door.", the same words as
  the map's, wherever it's done). The switcher beside the tiles lists the project's dungeons by name and
  kind (a dungeon, a town, a field, a house), and **New dungeon** makes one with a room to start from.
- **The welcome** (`welcome.js`), on a first visit (no autosave, after "The opening") and from New: what to make, in
  three tabs. **Start fresh**: **Take the tour** (about 5 minutes), a blank dungeon or a file, and the templates, a
  dungeon's shape to make your own. **The games' dungeons** (`temples.js`, `temple-art.js` their emblems): a tab for each
  game, sixteen each, the temples first and then the smaller ones; picking one builds it from the maker's copy of its
  game in the worker (maker/README.md, "The game's temples"), asking for the copy first where there's none (for one of
  Ocarina's, both games'). **Examples**: the samples as cards (`EXAMPLES`), each drawn as its dungeon from above
  (`dungeonpic.js`: its rooms where its map puts them, floors coloured by height, pits and water, the doors in their
  colours, its things and its start), with how many rooms it has, a plain title and a line; the finished one (the Lantern
  Keep, `done`) twice as wide and marked "Finished: play it through". The menu's Examples and The games' dungeons open the
  same dialog at their tabs; where a window can't hold it, the dialog scrolls inside. Opening one never asks
  "are you sure?": its toast says what happened, and its button brings back what was put away ("Opened The Lantern Keep."
  with **Back to My dungeon**, `replacedToast`; a blank one "Started a blank dungeon.", the tour "Started the tour with a
  blank dungeon."), in the room it was in (`files.js`'s `snapshot` keeps the route, `restore` goes back to it).
- **Coming back** (`app.js`, `state.js`): a visit that finds the autosave opens on the room the maker was last in
  (kept in this browser, `maker.room`: `keptRoom`), never the welcome, and says where they are in a toast over the room:
  "Welcome back to The Lantern Keep. You're in Crypt, where you left off." and what's next (the tour stopped part way,
  with **Go on with the tour**; + Room for a dungeon of one room; else Play and Build).
- **Empty places invite the next thing**, in one line with a button: an empty room (`rooms/easy.js`, `Invite`: "This
  room is empty: choose a part on the left, then click the floor." with **Start with a chest**, which opens Things with
  the chest in hand; gone once anything is put or the floor is touched); the map with one room (`map/easy.js`: "One
  room so far." with **Add a room beside it**); a palette category with an `empty` entry (`registerCategory`: Items
  with no item of the project's own, its line and **Make an item**).
- **Build** (`build.js`), which is Save as a ROM too: "Making your game...", then "Your game is ready", or, when it
  can't be made, its hints in plain words, each with **Show me**, a click to its place; without Majora's Mask, a button to
  choose it, and Build goes on. The game made is a whole one, and first comes **How your game begins** (`begins.js`,
  maker/README.md, "How its game begins"): right in the dungeon (what a new project has), in Clock Town, or as the game
  does; another choice is one step of the undo and makes the game again. Then the two ways to have it. **Save as a ROM**
  (`#ez-save-copy`, the `.z64`, the maker's alone, never shared) is the whole game with the dungeon in it, for an N64
  emulator or a flash cartridge; once saved, the next step is there (`#ez-open-rom`): in Rosalie's Mupen GUI, System, then
  Start ROM. **Save a file to share** (`#ez-save-patch`, the `.bps`) is what a friend puts on their own copy; once saved,
  **Share it with a friend** (`#ez-share`): a friend plays it on the player's page (`PLAYER_PAGE`, `../play/` beside the
  editor, so it's right on the site and locally); **Try it as a friend would** opens that page in a new tab with this game
  file already in it (handed over in the browser's own store, idb `try`, by a token in its address: maker/README.md, "The
  player's page"); **Open the player's page**; **Copy the link**; and, for a dungeon with things of Ocarina of Time's, that
  the friend needs that game too. A game that begins in Clock Town or as the game does, with no way in from there (no
  door in Termina, `map/actions.js`'s `waysIn`), says so first, "Nobody can get in yet", with **Add a door in Termina**
  (one step of the undo, in Clock Town, `addTerminaDoor`), and is made again. Its foot offers the game here and now:
  **Play this room** and **Play from the start** ("Test-play"). In a window 820 pixels tall or less its choices lie down
  and its foot is one row, so it fits 1280 by 720.
- **Help** (`help.js`): a drawer over the right side of the room (`.ez-help.ez-drawer`, `data-open`, the hook for its
  motion) that never resizes the room; its × or Escape puts it away (Escape once nothing else takes it: a held or
  chosen part, a menu, a dialog, Show me's spotlight, which Escape ends first). The tour on offer on top (Take the tour; Go on with the tour where it
  stopped, or Start it again; Take the tour again once it's done), then short how-tos with a picture each, in the
  tools' own names (the palette's categories and tools, Connect, + Room, Map, Small key, Build): put a part, raise the
  floor, connect a switch to a door, add a room, lock a door with a key, build and play. Each has **Show me**, the
  tour's spotlight on the thing it names (the palette, Ground then Raise, Connect in a bubble or the Switch, + Room, Map
  then the doors, Build), put away by Got it, Escape, or a click on the thing. Its foot (`about.js`) links the site's
  manual (`../manual/`, `MANUAL`) and names the app and its version, read from the page's `version.json`
  (maker/README.md, "The site"). **Your project** (`settings.js`, from the menu): its name, what it's about (a box
  that grows with its words), where Link starts ("the start point in the Entry room") with **Show me**, how its game
  begins (as in Build) and how time goes in it, going by or standing still (`begins.js`), with its hints under it and Done
  in the dialog's foot.
- **The tour** (`tour.js`), "Make your first dungeon": from the welcome's first choice, Help or the menu, a blank
  dungeon ("My first dungeon") made in seven steps: your room (the palette, the room, the 3D view), raise the floor
  (Ground, Raise, a drag), a chest holding a small key (Things, Chest, a click, the key in its bubble), a second room
  (+ Room), the door locked with the key (Map, the door, Small key), an enemy in the new room (its tile, Enemies, one,
  a click), and Build ("Your game file is ready"). Each step is a card with a picture and one sentence beside a
  spotlight (the page dimmed round it by an SVG mask, a ring on it, every click still going through), and the
  spotlight follows the maker within the step (Ground, then Raise, then the floor); a step on another screen takes the
  maker there (Take me there) or says how. A step waits on the project (the floor at two heights, a chest holding
  `GI_KEY_SMALL`, two rooms, a door with `lock: {key}`, an enemy past the first room; Build's on a build made since it
  began), never on a count of clicks; done, it says what happened with `sfx("done")` and goes on. Back and Skip move
  between steps (a step done already says so, with Next); Escape (when nothing else takes it) or × stops it, kept in
  this browser (`maker.tour`), and Help or the menu goes on with it where it stopped. It points at the other parts' own
  selectors (`data-category`, `data-part`, `.rc-palette`, `.rc-plan`, `.rc-peek`, `data-bubble`, `data-item`,
  `data-door`, `data-chosen`, `data-pick`, `window.editor.roomView`); the card keeps clear of an open bubble, the map's
  chosen door and Help. The tour's dungeon checks clean at every step and builds.

Every picture is the editor's own (`art.js`: `ui:*` for the frame, `help:*` for the how-tos, `tour:*` for the tour's
steps), and every button has a
tip: `Tip` or `tipProps` from `src/ui/tip.js`, for any part:

    import { Tip, tipProps } from "../ui/tip.js";
    html`<button ...${tipProps("Put a pot: click a floor")}>...</button>`
    html`<${Tip} text="This room is 60% full" where="above"><${Bar} /><//>`

The look is `easy.css` on `theme.css`'s variables (its own `--easy-*`, light and dark; above, "The look"): the frame
night, Build gold, a dialog rising on open and sinking on close; the dialogs are `dialog.js`'s
`Dialog`, and which one is open is `state.js`'s (`openDialog`, `closeDialog`). The test, `tests/easy-frame.js`, plays
it by mouse in a browser of its own (a first visit): the opening (the copy of the game chosen), the welcome (its tabs,
an example), the example opened on its first room; the strip's tiles, their fullness and a click from one room to another; Build's
dialog, its patch the command line's byte for byte and its copy to play saved; + Room (a room and its door, one step of
the undo); the hints light, a door taken away lighting it red, its hint in plain words going to the room, undone to "All
good"; the start shown from the project's dialog; Help (the tour on offer, a Show me in each how-to); Map and back, and
Map kept as Map in the words' view; the strip lying down in a 1280 by 720 window; the mode switch both ways on the same
room; the sound switch kept through a reload, with no welcome the second time. What it edited checks clean and builds.

`tests/easy-flow.js` is the flow from a first visit to a shared dungeon, in a browser of its own: the empty room's
invite (Start with a chest: Things open, the chest in hand) and the empty Items category's (Make an item); Help's
drawer, the room's width the same with it open, Escape and its × closing it, a Show me ended by Escape with Help kept;
the map's one-room card adding the next room, its toast in the strip's words; Build (how the game begins, each way in
turn; Save as a ROM and the step that opens it; Save a file to share and its step: its words, the player's page beside
the editor, the dialog inside the window), Try it as a friend would (the player's page in a new tab with the game file
"from the maker", every checksum checked), and a game that begins in Clock Town with no way in, and Add a door in
Termina; an example opened over the project ("Opened The Lantern Keep."), its toast's button back in the room left
("Back to A new project."); and a reload: the room left, and "Welcome back to ...".

`tests/easy-tour.js` plays the tour by the mouse in a browser of its own (a first visit): the welcome's Take the tour,
each step done as its card says with the spotlight checked on what it names (Ground and Raise and a drag; Skip and
Back; Things, Chest, a click and the small key; Escape stopping it and Help's Go on taking it up at the same step;
+ Room; Map, the door and Small key; the new room's tile, Enemies, an enemy and a click; Build), and the dungeon at the
end: two rooms, a door a small key opens, a chest holding that key, an enemy in the new room and the floor at two
heights, with no hint at all, built. Then Help's Show me on + Room. It prints the tour's clicks and time (24 and about
15 seconds).

`tests/easy-first.js` is a first-time maker on their own, without the tour, in a browser of its own: from the welcome
(the copy of the game, a blank dungeon) to a chest holding a small key, + Room, the door between them locked with that
key on the map, an enemy in the second room, a third room with the boss, and Build's game file saved, by the mouse
alone, on the free floor squares a maker would pick. The dungeon checks clean and builds; it prints the clicks and the
time it took (20 and about 5 seconds).

## Simple mode: connections, bubbles and the map (`src/wires/`, `src/map/easy.js`)

What a maker sees in simple mode (EASY.md) of what a part does and what it's connected to, and of the dungeon's map.
Advanced mode's map and inspectors are as they were; all of this answers only while `isSimple()`.

**A part's bubble.** A part chosen on a room's plan gets a card beside it, kept on screen as the plan pans and zooms
(`plan.watch`), 260 pixels wide, kept above the plan's foot (its zoom, its line of words, the toasts): its picture and name, and
the few settings that matter as pictures and plain choices. A chest: what it holds (first the treasures a maker wants
most, `FEW_CHEST`: the four Rupees, the small key, the boss key, the map, the compass, a heart, a piece of heart, a
heart container, bombs; above them the project's own items, each its picture as the items part shows it, `ItemPic`,
the runtime's chest of one; More items shows the rest of the game's common ones as pictures, `item:<name>`, and the
others in a list of words, the project's first), small, big or ornate, and "From the start" or "Appears when..." by a
connection. A pot or crate:
what's inside. A torch: lit or not. A block: its weight. A switch: stays down, pops back, on and off, and big for a
Goron's pound. A crystal: what touching it does (nothing, heals, hurts, gives Rupees) and how much, how it moves (still,
spins, bobs, circles), and "From the start" or "Shows up when..." by a connection. An enemy: which, and how many (a copy
added or one deleted). A pickup: what. A sign: its words, with Write to its message's view. A person, the boss and an
item: Open, to their own views. Every bubble has Turn (a picture button; Q and E turn it too), Connect (where the part
can cause something), Delete (with Undo in its toast) and More: advanced's inspector for it (`inspectorFor`), every
field, in a drawer. No flag, switch number, pointer or coordinate is shown.

**Connections.** `src/wires/model.js` reads what causes what in a scene from the project as it is: a switch's flag and
what waits on it (bars' lock, a chest appearing, a block gone or appearing, a torch lit, a thing shown), a torch lit
setting a flag, a room beaten (a chest appearing as it's cleared, bars that open then), a chest opened, the small keys
and the doors they open (paired by how near they are; the boss key and the boss door), and the rules (events: their when
and then). They're lines on the plan (`plan.addLayer`) from cause to effect, a picture at each end, the other room's
name in a chip by the wall where one end is in another room ("from Crypt", "to Hall" with an arrow toward the wall);
a room with enemies has an "All beaten" badge, on the free floor nearest the room's north-west corner (`clearSpot`: no
part, start point or way out under it, nor under its words). The chips never overlap or leave the plan: the ends alike
(the same words on the same side, near each other) share one, with a dot of each line's colour; each sits inside the
room past a door's marker, moved along its wall off the others, off the Room button and the badge and above the foot;
a line too short to see (a
door's, its other room just through it) is its chip alone, with its knob in the chip. Connect lights
what the part can change in this room and the doors on its walls; a click connects it, one step of the undo
(`src/wires/connect.js`): a free switch flag of the scene picked and set on both, bars made to face the cause's room, or
a rule made where a plain flag can't say it (a room beaten elsewhere, a chest opened, two switches into one door: all of
them). A click on a line's knob offers Cut, which takes the connection off and frees what it leaves unused (a rule that
fed nothing else, a torch's flag); a rule left with one cause becomes a plain connection again. In a bubble each
connection is a sentence, and a rule's is said once: from a cause, its whole sentence (Cut takes that cause off); to an
effect, what the rule does there (Cut takes the effect off the rule, `cutWait`). Two causes of a kind are told apart by
where they stand ("switch, top left"); rooms are named as names ("the bars to Vault", `roomWords`, on
`src/easy/words.js`'s `pretty`); a sentence ends ", every time" where its rule does it again, and "another crystal shows
up" where both ends are alike.

**Rules.** An event is a connection with a sentence ("When every enemy in Arena is beaten, the bars to Hall open and a
chime plays."), its bubble a small sentence builder (Link standing on a spot, every enemy beaten; then what it opens,
the chime, once or every time). Parts (`src/wires/parts.js`): Rule (puzzles; Link standing on a spot sets a flag to
connect; on a floor), and in doors Door, Bars, Boss door, Opening and Passage, put on a room's wall where another room
touches it (`fits()` says where), and Start point (on a floor with nothing else there, off a way out).

**Hints on the plan.** `src/wires/hints.js` marks each of the check's problems in this room on the part it's about, with
one plain sentence, and the keys that don't add up on their doors; a Fix it where the fix is plain (a lock with no key:
a chest with the key put in; a part outside the room: moved in; two rooms touching with no door: a door added). A
waiting part says what it waits for in a kind's own words ("Nothing makes it show up yet: connect a switch to it."), and
a hint's card opens on the side away from the 3D peek.

**The dungeon's map** (`src/map/easy.js`, `/scenes/N` at priority 20): the rooms from above as big tiles (their floors
as the advanced map draws them; fitted between its tools and its line of words, each named in the biggest size that fits
clear of its door marks and the flag), dragged into place (snapping, their doors following), a door drawn by dragging
from one room's wall to the room it touches, the doors as pictures with their locks, the green start flag dragged to a
room, a double click opening a room. Its tools (`src/map/easy.css`): **Room** (a room added), and the zoom (+, −, fit)
in the same dark group as the room view's corner; its kind (Dungeon, Outdoors, Indoors) a segmented choice. Beside it: the dungeon's name (its title card's words), its kind and music, the
chosen room or door (the door's kind and what opens it: freely, a small key, the room beaten, a switch, the boss key),
the keys adding up in words ("2 locked doors, 2 keys: all good.", with Fix it when they don't), what's wrong on the map
with Add a door, and the doors in Termina (where Link comes in from the game's own world, moved with the game-room
picker, and whether leaving brings him back out there). The pictures (doors, locks, the start, a connection's ends, the
items) are `src/wires/art.js`'s.

The test, `tests/easy-connect.js` (run by `test-editor.js`), by the mouse in simple mode: in the puzzles sample, a
chest's bubble (the treasures a maker wants most first, the rest behind More items) and what it holds changed; a rule
said once in a bubble, in words with no raw room name; the room beaten cut from a chest and connected again from its
badge; a switch's line to bars cut and connected again with Connect (the same switch flag on both, the bars facing the
switch's room, no number seen); a small key deleted and the hint on its door fixed with Fix it. On the rooms sample's
map, a room added, its door deleted (the map's hint then), a door drawn between the two rooms and locked with a key, the
keys put right with Fix it, the start flag dragged to the gallery; the room names written as names, off the door marks.
In the items sample, the vault's chest of the berry: its bubble shows the project's items first by their pictures (the
berry's marked by its painted icon, and named, More left shut), and the gem put in it by its picture. Each edited
project checks clean and builds.

## Simple mode: the parts that move

The parts that move and what sets them off (maker/README.md, "Things that move"), put and set by the mouse, on the plan
and in the big 3D view alike. In the palette's Puzzles: **Crystal switch** and **Eye switch** beside the Switch, **Gate**
and **Moving platform**; in Creatures, **Guard**.

- **Where a part stands** is read in one place (`src/rooms/spots.js`), as makerkit reads it: on its cell's floor, hung on
  the wall beside it, or at a spot of its own; and what goes with it as it's moved, turned or copied (its path, the part
  of the room a rule waits on). An eye switch goes on the wall the pointer's nearest, never on open floor.
- **A gate** (`src/rooms/movers.js`) shuts the way it's put in, from wall to wall: moved, turned or copied to another way
  it's fitted again. Its bubble has which gate, how wide (Wall to wall, or so many squares), how it opens (Rises, Sinks,
  Slides, Goes) and what opens it, by a connection; until something does, a hint says so.
- **A platform** is put with a path that suits its place: across the pit it's over, up to the ledge beside it, or along
  the floor. Its bubble has which one, how big, how it goes along its path and what starts it.
- **A path** (`src/rooms/paths.js` its rules, `src/wires/path.js` what's drawn) is a line from the part to its stops, with
  arrows the way it goes: a stop dragged (or moved with the arrow keys), one more made by the + on a leg, and, by a click
  on a stop, a platform's put higher or lower, or the stop taken away. Each is one step of the undo; a stop let go behind
  a wall goes back, with why. A guard's beat is the same, on the floor.
- **A guard** walks its beat and sends Link back to where he came in when it sees him. It's a creature of the project's
  (its page: "It catches him", "Walks a beat"), so its look and its sight are changed there.
- **Any thing drawn as one of the games' models** can take these too: a path to go along, and what it does as what it's
  connected to happens (`src/wires/mover-body.js`).
- **A rule** can wait for the foes of one part of the room only: "The foes round it are beaten", and how far round it.

Advanced mode draws the same paths on its plan, and its inspectors have every field of these. The test, `tests/easy-movers.js`, does all of
this by the mouse in a room of its own, two halls joined by a way two squares wide, and a pit: the gate fitted and
connected to a crystal switch, an eye switch on the wall, the platform's path drawn over the pit, the guard's beat, a
rule for the foes round its spot, and a gate turned, moved, copied and widened. The room checks with no error, and builds.

## Simple mode: the game's own things

The 92 things of `kind: "prop"` (maker/README.md, "The game's own things"), each a part of the palette with its own look
and the choices it has. What there is and what each has is the format's own table, carried by its schema
(`schema/props.schema.json`, read by `src/props/table.js`), so a new row there is a part here by itself: its words are
`words.js`'s (what it's called and does, where the palette keeps it, what its choices are called), its look `looks.js`'s
(the models its actor draws, or `art.js`'s mark for what's only in the air).

- **In the palette** they brought three kinds, Platforms, Traps and Nature, and headings in Things, Scenery and Puzzles
  (`words.js`'s `GROUPS`). **Find a part** (the box over the tiles, or the / key) finds any part of any kind by its name.
- **Putting one** (`parts.js`) puts it where it works: what hangs on a wall on the wall the pointer's nearest, a web or a
  wooden panel across the way it shuts, what floats on water only, a lift over the pit it's put on from edge to edge, a
  blade trap to slide straight; with a first path and a switch flag of its own where it can't do without one.
- **Its bubble** (`bubble.js`) has only what it has, in one order for all: which of its kinds, its size and colour; how it
  goes along its path, or how far it's pushed; what's in it; how high; what makes it come, go or start; what it sets off.
  Both of these last are connections, as a switch's or a gate's are. A copy has flags of its own.
- **In the 3D view** each goes along its path as it does in the game: at its pace, resting at its ends, turning or rolling.
- Advanced mode's inspector (`inspector.js`) says what it is in a sentence and has every field.

The test, `tests/props.js`, puts every one there is by its part and checks it, then does a room by the mouse.

## Simple mode: characters

People, conversations, the boss and its attacks, items and words as a first-time maker meets them (EASY.md): pictures
first, plain words, no names of messages, flags or cards, and every change one step of the undo. These views answer
only while `isSimple()` (registered at priority 20); advanced mode's views above stay as they are.

- **A person** (a room's person, `src/people/easy-person.js`): their look as eight picture tiles (our own symbols: a
  hammer for the carpenter, an apron, a pinwheel, a ball of wool, a rock, a fish, a leaf, a book; never a likeness),
  their name the view's heading, written as a name ("Day"; a click on it types it in place, as the maker wrote it), a
  sentence saying who they are and when they're around; what they say as the game's boxes (a click opens the
  conversation; "Give them words" gives a quiet person a first line); when they're around as three days of morning,
  afternoon, evening and night blocks, each clicked Here or Away (hours that aren't whole parts keep today's timeline,
  `hours.js`); their shop, each thing sold its picture, its name and its price (a stepper), sold or taken away (with
  Undo), "Sell something" picking by picture.
- **A conversation** (`#/talks/NAME`, or a person's or a sign's own, `easy-talk.js`): read from the top as speech
  bubbles in the game's box (`MessagePreview`), a click on one writing in it in place; a + between any two steps adds
  Says, Asks (a question with two answers, a third where the box has room, each answer its own way), Gives (an item by
  its picture, or Rupees), Takes Rupees (what if he's short), Only if (the first time and after, "Link has the Lucky
  Charm", or "after Mira gave Link 20 Rupees": what the project already remembers, in words, `story.js`), Remembers
  (what it remembers said as what happened). The words it makes are named from the person and the step, unique
  (`refs.js`'s `freshName`), and never shown. A step moves up or down or is taken out (with Undo).
- **The boss** (a room's boss of the maker's own, `src/boss/easy.js`; the game's own are "The game's own fights" above):
  its look as seven picture tiles (a flame, a mask and a sword, a
  frog, a snowflake, a lizard, a cloaked figure, a wolf); Easy, Normal or Hard (its health and its pause between
  attacks, from makerkit's ranges, `parts.boss.tables`' `health` and `pause`; an angrier phase a quarter quicker;
  numbers of its own light Custom, its words the level they're nearest); its attacks as picture cards (charge, slam,
  volley, summon, grab, each a little diagram), added from a pop-up of the five and taken away; "Gets angrier at half
  health" (a second phase from half its health, the same attacks shuffled); its title typed and shown in the game's
  title card; its music (Fight, Big fight, the room's own); what Link can't use in its fight as switches; and what's
  left when it's beaten (a heart container, a blue warp out).
- **An attack** (`#/cards/NAME`): its picture, what it does as five tiles, and how strong, how fast, how long its
  warning lasts and how many as sliders in words ("Takes a heart", "Steady", "Short"): no frames, no units.
- **An item** (`#/items/N`, `src/items/easy.js`): its name, its picture painted big (`IconPainter`), what it does as
  nine pictures, its numbers as sliders in words, a mask's power as tiles, "Used up when used", and where Link gets it:
  each place in words with Show me, and buttons that lay it in the room the maker was last in (once) or have a person
  sell it; a chest that holds it is listed there too ("A chest in ... holds it"), put in one from the chest's bubble.
- **Words** (`#/text/NAME`, `src/text/easy.js`, the writer `src/text/writer.js`): the game's box with the words written
  in place; a toolbar of pictures paints the words picked in a colour, puts a button's picture, Link's name or a new box
  (the marks are written, never shown); the box's kind as pictures (plain, Tatl's, a sign's, at the top, at the bottom);
  and what shows it ("Mira says this first"), each a link; its heading says whose words they are ("Mira's words", "A
  sign's words", "The boss's title"). `#/text` is every bit of words in its box, grouped by who says it.
- **The palette's parts** (`src/rooms/palette.js`): People (one per look: a person of that look saying hello), Boss
  (one to a room: elsewhere it says "This room has its boss already."), Items (each of the project's items, laid where
  it's clicked, once, and New item, which makes one and opens it).

The pictures are the folders' `art.js` (`look:`, `boss:`, `attack:`, `use:`, `power:`, `gi:`, `talk:`, `box:`,
`refuse:`, `reward:`, `music:`, `item:`), drawn on the 48 grid in ink with a thin light rim on a dark panel. What the
views share is `src/people/easy-ui.js` (picture tiles, switches, sliders in words, a view's head, sections, an undo
toast) and its look `src/people/easy.css`; an item's picture and the item chooser are `src/items/pics.js`.

The test, `tests/easy-characters.js` (run by `test-editor.js`, in simple mode, by the mouse): in the people sample, a
person's look changed, a line of their conversation written in place, a question with two answers added and an answer
typed, a gift added and its item picked by its picture; a message written with a colour from the toolbar on a word
picked by a double click, its box made Tatl's, the words list; the palette's People, Boss and Items parts put by their
`place(ctx)` (and the Boss's `fits` after); New item opening its view; a person's name shown as the heading and typed in
place; in the boss sample, its own numbers a lit Custom, the boss made Hard (its health and its pause from makerkit's
ranges), an attack added and taken away, "Gets angrier at half health" off and on, an attack made strongest on its
slider; in the items sample, an item's use changed by its picture and the item laid in a room. Each edited project
checks clean and builds.

## Cutscenes

The cutscene maker (`src/cutscenes/`; maker/README.md, "Cutscenes", for the format and the runtime): the project's
cutscenes at `#/cutscenes` and a cutscene's editor at `#/cutscenes/N`, the same views in simple and advanced mode
(registered at priority 10 in `index.js`: the timeline is the beginner's tool and keeps every setting). Simple mode
reaches them by the top bar's Cutscenes, advanced mode by the tree's Cutscenes section (its + makes one in the first
room, played as Link comes in). Laid out like a video editor's:

- **The list** (`view.js`, `CutscenesView`): a card a cutscene (its name, what starts it, its length, its tracks as a
  strip of coloured clips), its delete with Undo; and Make a cutscene: where it happens (a dungeon's room) and what
  starts it (Link steps on a spot, comes into the room, or comes in by a door), then Make it, which opens it with a
  camera, a words and a Link track ready.
- **The preview** (`stage.js`): the cutscene's dungeon in 3D (`Room3D`, makerkit's preview of the scene) seen through
  the film's camera at the playhead, 4 by 3 as the game shows it, with a shake's jitter; or "Look around", the view
  free to turn (a shot is framed there and taken with "Use this view"), the film's camera and what it looks at marked.
  Each of them stands in it as the rig's mannequin (Link's green), where they are and posed as their pose clips have
  them then. Over it: a mark by name for Link and each person, where they are and what they do then (walking, the
  animation playing, posed), the one speaking lit; the box of words up, its speaker, and "Waits for A" on a box the film waits for; the screen's fade or
  flash in its colour; the music and sounds playing. A spot field waiting ("Choose in the view") takes the point the
  next click lands on. The two ways to look stand in the black beside the picture, never on it; in a window 820 pixels
  tall or less simple mode's room strip goes while a cutscene is open, so the picture has its height, and on a narrow
  screen the picture, the timeline and the panel are one under the other.
- **The panel** beside it (`inspector.js`, `ClipPanel`): the chosen clip in plain words. When it starts and how long it
  lasts (and To the playhead), then its kind's choices as picture tiles and sliders: a camera clip's shot (still, move,
  circle, follow, close-up, two people) and its own (Use this view, Start from this view and End at this view, the spot
  it circles, who it follows or faces, how far, how high, the way it starts and how far round, the easing), Glide and
  the zoom; words' speaker, the words typed in the game's box (`BoxWriter`, a message written into the project's text
  for a new clip), words written before, and whether the film waits at the clip's end for the player; what Link or a
  person does (walk or run to a spot, turn, face someone or a spot, jump to a spot, animate, pose); the screen's fade
  out, fade in, flash (a colour) or shake and quake (a strength); and music (a song), silence or a sound. Go to its
  start, Copy it after, Delete. With nothing chosen, the panel has the **recipes** (`model.js`, `RECIPES`: Show the
  room, Someone speaks, Two people talk, Walk in with the camera following, Look at something, Big arrival, Surprise!,
  Fade to black and back), each adding its clips at the playhead in one step of the undo, set up from the room, its
  people and where Link stands then; the **ready animations** (below), put in for whoever is chosen; the way into the
  **puppet studio**; **what starts it** (choosing the spot makes or moves the event in its room that
  plays it, `setTriggerSpot`; a door is one of its room's), Only the first time and The player can skip it; and a few
  lines of how-to.
- **Animate** (`animpick.js`, `ActPanel`): the animation library (the manifest's `"animations"`): Link's 675 by
  group as chips with their counts (Feelings, Stand and wait, Walk and run, Story moments...) or All, a search by any
  word of a name, a row each (its name in words, its length, a loop's mark), a person's their look's; a pick is the
  clip's animation and its length. Then its speed (frozen on one frame to four times), where it starts and ends (its
  trim, in frames and seconds), Loop (its own by default), the blend in from what they did, and "Fit the clip to the
  animation".
- **Pose: the rig** (`rigpanel.js`, `RigPanel`; `rig.js`): a pose clip made as an animation program keys a layer. A
  mannequin of plain shapes (`rig.js`'s `mannequin`, three.js, no likeness of anyone), posed at the playhead with the
  very math of the runtime's pose layer, turned by a drag (and Front, Side, Back), a joint picked by a click on it or
  from the list (a look without it said so); three sliders in the joint's own words (raise forward, raise outward,
  twist...), the mannequin following live and the bend kept as it's let go: on a key it changes that key, between keys
  it makes one there (auto-key). The clip's keys are diamonds on a strip (a click goes to one) and on the timeline's
  clip; the key before and after, Key here, Delete this key, each key's ease (Smooth, Steady, Slow down, Speed up,
  Snap), keys past the clip's end lengthened to or squeezed in. Reset the
  joint or the pose, Mirror (left and right swapped), Copy and Paste a pose; 20 ready poses (a key at the playhead:
  arms up, point, think, shrug, bow, salute...); the ready animations, folded away once the clip is one (and how many
  times a looped one goes round); **where it takes them** at that key (ahead or back, off the ground, to the side, spun
  round, head over heels); Exactly this pose (the whole stance, or laid over what they're doing); and Keep the last pose
  to the film's end.
- **Ready animations** (`moves.js`, `movepick.js`): 190 of the maker's own, in ten groups: standing about, gestures,
  talking, feelings, daily life, dances, jumps and flips, fighting, hits and falls, and epic (flight, dashes, beams,
  bursts of power, a great orb). None is read from the game. Each is written as a few steps in `moves.js` (a stance by
  name or its bends, a time, an ease, where it takes them) and made into keys by `keysOf`, which stands the lowest foot
  on the floor, keeps feet flat where they stand and goes the way round a step means. The picker shows them as tiles
  whose little figure moves while it's pointed at, with a search. An epic one brings its flashes, shakes and sounds
  (`effectsOf`) as clips on the screen and sound tracks: they follow the clip when it's dragged or copied, and go when
  it's deleted, as long as they're as they came. A new one is a line of `MOVES`.
- **Puppets** (`puppetstudio.js`, `puppetstage.js`, `puppet.js`): stop motion made as it is with dolls on a table, a tab
  beside the timeline. The set is the room with Link and its people as dolls; dots on the chosen one are pulled to move a
  hand, a foot, an elbow, a knee, the head, the chest or the hips (`pull`: an arm or a leg follows its hand or foot, and
  the knees bend when the body is pulled down and the feet stay), one on the floor slides it and one turns it. **Snap**
  keeps the picture and puts a copy after it to go on from, and the ghost shows where each doll stood in the picture
  before. The strip under it has every picture; each can be held longer, moved or deleted, and Play runs them at the
  game's own speed at a pace from jumpy to smooth. Beside the set: who's on it, ready poses, mirror, copy and paste;
  "Let it act" (walk or run to a spot, or any ready animation, made into pictures to change after); pictures filled in
  between two; every joint's sliders. Everything is kept as it's made, one step of the undo each. On the timeline the film
  is a clip with a line at each picture; a double click opens it again. Keys: S or Enter snaps, the arrows step, Space
  plays, Delete takes a picture out, G is the ghost.
- **The transport and the timeline** (`timeline.js`): to the start, Play and Pause (Space: the game's 20 frames a
  second, stopping where a box waits for the player, as the game does), the time, Add a track (camera, words, screen,
  sound, and the moves of Link or a person who has none yet), the zoom and Snap. Under it the ruler of seconds (pressed
  and dragged to scrub, the film's end dashed, an A where a box waits) and a row a track: its head (its picture, its
  name, hide it from the film, + a clip at the playhead, x the track) and its lane of clips in the kind's colour. A clip
  is dragged to move it and by an edge to make it longer or shorter, each drag one step of the undo, snapped to the
  playhead, the other clips' ends and the half seconds while Snap is on; a double click in a lane adds a clip there,
  set up from the film at that moment. With the timeline focused, Delete, the arrows (a frame; with Shift, half a
  second), Ctrl+D (a copy after it), Home and End.
- **The model** (`model.js`): the film at any moment as the runtime plays it (`filmAt`: everyone's place and way,
  the animation they play and their pose then, `castAt`; the camera, `cameraAt`, each shot as En_Maker_Cutscene places it and a glide eased in frame by frame as
  `ModBossCam` does; the words up; the screen's cover; the music), a cutscene's length, the boxes that wait, the
  clips' words, the recipes, and the store's edits (a rename the events follow, a delete that lets them go).

Its test, `tests/cutscenes.js`: the sample's list and editor (its tracks, clips and marks, the box up at 3 s), the
model's Ada at her walk's end, Link waving and Ada posed, a clip dragged and made longer (each one step of the undo),
one added by a double click and deleted, a shot changed, a walk's end clicked in the preview, Play stopping where the
box waits, a recipe; Link's animations by group and by a search (a pick its length), Ada's her look's four, a ready
animation on the rig (its keys on the timeline, a looped one gone round more times), a bend between keys keyed there,
taken off the ground and mirrored; an epic animation from the picker, its effects moved and deleted with it; the puppet
studio (a hand and the body pulled, Snap, hold, move, delete, a flip acted out, pictures filled in, a walk, Play); a new cutscene made from the
list, a recipe, its spot (an event made to play it), renamed (the event following) and deleted (the event too, Undo
bringing both back), each edit checking clean and building; and simple mode's Cutscenes button.

## Test-play

Play the dungeon in the editor, in the browser's own N64 emulator, from the room on screen or from its start, and come
back to editing as it was (`src/play/`, classes `pv-`; maker/FINISH.md, part 2).

**Play.** Beside Build: in simple mode's top bar a Play button with two choices, "Play this room" (the room on screen;
with none open, "Open a room first, then play it") and "Play from the start" (where the dungeon begins), in the same
popover as the menu's; in advanced mode's top bar a Play button (its play picture, in the accent's outline) opening a
menu with the same two (`buttons.js`). Build's dialog offers them too ("Play from the start", "Play this
room"). Play (`openPlay(from, ptr)`, `state.js`) opens the play view over the editor and goes:

1. the maker's copy of the game: without one, the view asks for it (the editor's own `chooseRom`) and goes on;
2. the check, of the project as it is: with an error nothing is built or played, and the view lists what to fix (in
   simple mode the hints, `hintsOf`, in advanced mode each error's words and place), a click going to each;
3. the test build in the worker: `kit.build(project, {test})`, `test` the room's `{scene, room}` or `{start: true}`
   (makerkit's `api.build(..., test=...)`: Link starts there, part 1's "start here"; its answer's `test` says where);
4. the game: the test build's ROM handed to the emulator's host page in a frame (`view.js`), and let go of here.

The play view: the game as large as the window allows (4:3, on black); its controls in a card beside it
("The controls", below), which the game hears from its start with no click on it first;
what the live block says, in the editor's words: "In" the room by its name and the dungeon's title, with Link's hearts,
"Outside your dungeon" in a scene of the game's, "Starting the game..." before it's there, or, with a runtime that has
no live block, "Playing" with a note that where Link is isn't shown; **Restart here** (the console's reset: the game
boots again, into the test build's start); **Back to editing** (the game stops and its frame goes; the project, the
route and the undo are as they were, and nothing of the game is kept). While the view is open, the editor's keys stay
out of the game's way (a capture listener stops them before the editor's shortcuts). The game stopped (its frames still
for 3 s while shown and not paused, or the core failed) says so, with Restart here and Back.

**The emulator.** `maker/web/emulator.py` (stdlib, run by `make-page.py`): EmulatorJS (`@emulatorjs/emulatorjs`,
GPL-3.0) and its N64 core, mupen64plus_next (`@emulatorjs/core-mupen64plus_next`, GPL-2.0), fetched from
registry.npmjs.org at their pinned versions, each tarball checked against its pinned sha512 (the registry's
`dist.integrity`), kept in `maker/web/.cache/` (git-ignored), and written to `dist/emulator/`: EmulatorJS's `data/`
(the loader, `src/`, `emulator.css`, `compression/`, `localization/en-US.json`), the core's `mupen64plus_next-wasm.data`
and `-legacy-wasm.data` and its report in `data/cores/`, both licenses (the core's read from its own archive: a 7z,
read by emulator.py's small reader), `SOURCES.md` (the versions, where they came from, their sources) and the host
page. Our one change, written in SOURCES.md: no update check (EmulatorJS's constructor fetched cdn.emulatorjs.org's
version.json; the line is replaced by a comment, and emulator.py fails if it isn't there once). Nothing of it is
committed. `python3 maker/web/emulator.py --dist DIR` writes it alone. Bump a version: its tarball's `dist.integrity`
from the registry goes beside it.

**The host page.** `maker/web/emulator/play.html` and `host.js`, written to `dist/emulator/`: EmulatorJS for one ROM,
given by `postMessage`, the parent (the play view, or the player's page) on the same origin; a message from anywhere
else is ignored.

- parent to host: `{type: "rom", bytes: ArrayBuffer, name, live: {address, magic, size} | null}` (once),
  `{type: "pause"}`, `{type: "resume"}`, `{type: "reset"}`, `{type: "stop"}`;
- host to parent: `{type: "ready"}` (send the ROM), `{type: "started"}` (the game runs; again when its frames go on
  after it stopped), `{type: "live", ...}` about twice a second once RDRAM is found: `emuFrames` (the emulator's frames
  since the start or the last reset) and, while the live block's magic is there, `magic: true` and its fields
  (`frames`, `sceneId`, `room`, `booted`, `entrance`, `makerScene`, `health`, `pos` [x, y, z]); otherwise
  `magic: false` (and `none: true` with no live block given); `{type: "stopped", reason, message}`, `reason` `"frames"`
  (no frame for 3 s while it ran, shown and not paused), `"failed"` (the core didn't start) or `"stop"` (asked).

The keys and the pads are the maker's own ("The controls"), read in the host page and given to the core as the N64's
pad: EmulatorJS's own settings of them are put away. What a player changes of the sound in the emulator's bar is kept in
their browser (`maker-play`).

It starts EmulatorJS with no databases, no local storage, no netplay and no way out of its own menu, and loads its
scripts in the loader's order; nothing is fetched from outside the page's own server (the tests watch). The core asks
for a screen wake lock without waiting for the answer: the host page catches the refusal.

**RDRAM**, found in the core's memory (`EJS_emulator.Module.HEAPU8`; the core exports no call for it). The N64's boot
code copies the ROM from 0x1000 to its entry point (the header's word at 8, 0x80080000), so the ROM's words from there
are in RDRAM at that address, as 32-bit words in the core's own byte order (the wasm's, little endian). The game clears
its entry stub (the first 0x60 bytes) once it has run, so the host page looks for the words from 0x100 in: the first
found with `Uint32Array.indexOf` over the heap, then the next 1 KB of them compared; the place is RDRAM's start when its
osMemSize (0x80000318, written by the boot code) reads 4 or 8 MB, which the core's own copy of the ROM never does. A
byte at an address is then `heap[base + ((address & 0x1FFFFFFF) ^ 3)]`. It's looked for on the first four ticks, then
every 2 s until it's there (a look over the heap's gigabyte costs a moment); once the game runs, the first look finds
it. `window.MakerHost` is what the tests read: `rdram` (base and size), `read(address, n)` (bytes in the N64's order)
and `find(bytes)` (every address in RDRAM where they are). `tests/play.js` proves it found right: osMemSize 8 MB, the
boot code at 0x80080060 the built ROM's at 0x1060 byte for byte, and the pool's header (its magic, format and the
runtime's id, from runtime.json) once in RDRAM, cleared by Restart here and read in again as the game boots.

**The live block** (part 1's `ModMakerLive`): its address, magic and size are runtime.json's
(`values["&gModMaker.live"]`, `MOD_MAKER_LIVE_MAGIC`, `sizeof(ModMakerLive)`: `liveSpec()`), never a number of the
editor's; with a runtime that has none, the view gets no place and says so. The host page reads it at that address
only while its magic is there, its fields as `mod_maker.h` lays them out (`host.js`'s `readLive`).

**The player's page** (`maker/web/play/`, `dist/play/`) shares the host page, the controls and the editor's
store for the copies of the games: maker/README.md, "The player's page".

**Its tests.** `tests/play.js` (run by `test-editor.js`, which launches headless Chromium with WebGL 2 by SwiftShader,
`--use-angle=swiftshader --enable-unsafe-swiftshader`): in advanced mode, Play with an error in the project lists it
and starts nothing; in simple mode, by the mouse, the core sample's second room played: the check, the test build, the
play view's title, the game's frames going on, RDRAM found right (above), the keys card the controls as they're kept,
another layout chosen in the panel while the game waits and played with, the live block saying that room of the
project's scene with no button pressed, a held key walking Link with no click on the game first, Restart here rebooting
the game, Back to editing (the game and its frame gone, the project and the route as they were), and Build's dialog
offering Play. A runtime without the live block fails it (`LIVE_GUARD` in the test, off; on, it would report "skipped"
instead). `maker/web/test-play-page.js` is the player's page's (maker/README.md, "Testing").

### The controls

What Play's keys and game pads are (the owner's decision, Dec 26: maker/HANDOFF.md): the same in the editor and on the
player's page, kept in the browser (`maker-controls`), and read by the host page as they're changed (`src/play/input.js`:
what's set, and how it's read).

- **The keys**: two layouts, and every button's changeable. The maker's own, the one it starts with: W, A, S and D walk,
  Space is A, J is B, K is R, L is Z, the arrows are the C buttons as the game's screen has them, Enter is Start and M is
  L; Mupen64Plus's own: the arrows walk, Left Shift is A, Left Ctrl is B, Z, X and C are Z, L and R, and I, J, K and L the
  C buttons. In both, F held runs the game faster, 1 keeps this moment and 2 goes back to it, and a key held walks
  softly.
- **A game pad** the browser knows works at once: with its buttons where the N64's lie (A below, B left of it, the C
  buttons on the right stick and the other two), or by its letters, which a Nintendo pad starts with. One it doesn't know
  is set up by pressing each of the N64's buttons in turn. Each pad's is kept by its name.
- **Rosalie's Mupen GUI's own**: its settings file (`mupen64plus.cfg`) chosen in the panel gives the keys or the pad set
  there, with its dead zone and its reach (`fromMupen`), as one more layout to come back to; the file is read in the page
  and nothing else of it is kept.
- **The stick** reaches what the N64's does (`stick`): 85 straight and 69 by 69 into a corner, eight-sided as its gate is.
  The core's own dead zone is off, so what the game reads is what's worked out here.
- **The card** beside the game (`KeysCard`, `src/play/controls.js`) says what Link does and what to press for it, the pad's
  names too once one is plugged in, with **Change the controls**; **the panel** (`ControlsPanel`, `src/play/pad.js`) has a
  drawing of the N64's pad: a button clicked and then a key or a pad's button pressed is its, the one that had it getting
  the old one; what's pressed lights up, so a layout can be tried first. It opens over the game, which waits, and from
  simple mode's menu, advanced mode's Play menu and the player's page.

Its test is `tests/controls.js` (the layouts, a key given, the settings file and one that isn't, pads known and unknown,
all kept through a reload), and `tests/play.js` plays with another layout and reads what reaches the game.
