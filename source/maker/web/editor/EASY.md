# The easy editor: simple mode

The owner's ask (2026-12-19): "refine the Makers UI and tools to be easy to use and understand for anyone just like
mario maker". Phase 4 built an editor that can make everything; this is the editor anyone can pick up. It sits on the
same project format, makerkit and checks: simple mode is a new face, and advanced mode is the editor as it was.

## What a first-time maker meets today

- The first screen is a form (the project's name, "a spawn of one of the project's scenes", "spawn 0, room room1"),
  not a room to make. Nothing says what to do first.
- Four panels at once (the tree, the view, a side panel, the inspector) and Problems at the bottom, a quarter of the
  window even with nothing in it. The room itself, the fun part, gets about a third of the screen.
- The tree is the file's outline: Scenes, Places, Items, People and talks, Boss cards, Text, Flags. It's how the data
  is kept, not how a dungeon is thought of.
- Words of the format everywhere: scene, spawn, way, put, piece, cell, brush, letter, flag (kept, for the cycle),
  switch flag 4, chest flag, collectible flag, "units a frame", "KB of the room's objects", "Every field, as the format
  has it", names such as keep_title and mira_after, and x, y and z in the game's units.
- Floors are letters ("a: floor at 0", "P: floor at 80") the maker has to keep track of.
- Things on the plan are two-letter tokens (En, Ch, Ev); "+ Thing" and "+ Piece" are menus of words.
- Puzzles are flags: a chest is "Opened: 2, use 5, free"; an event "sets arena_cleared (for the cycle)".
- Looks (people, bosses) are words with no picture; numbers where a feel would do (a pause of 40 = 2 seconds).
- No guided start, no examples with pictures, no tips; the ROM step is a technical button.

## The rules of simple mode

1. **One screen to make on.** The maker is always looking at a room of their dungeon, as big as the window allows.
   The dungeon's map, a person's talk and the boss open from the room or the top bar, and close back to it.
2. **Pictures first.** Every part, tool and look has a picture (`src/ui/art.js`, our own). A palette of them is how
   things get in; a word or two under each picture; a one-line tip on hover.
3. **No codes in sight.** No ids, letters, flags, pointers or coordinates. The editor names what it makes (the words
   of "Mira, first" rather than mira_hello), keeps a floor's letter to itself, and places by the plan. Heights are
   steps, sizes small/medium/big or a slider, times short/long or seconds on a slider.
4. **Connect, don't configure.** Cause and effect is a line drawn from what makes it happen (a switch, a torch, the
   room cleared, a key, a chest opened) to what it changes (a door, bars, a chest appearing, a block, a thing shown).
   The editor picks and frees the flags behind it.
5. **Everything undoes.** Big Undo and Redo; an eraser; no "are you sure?" (Undo instead, with a toast that offers it).
6. **Instant feedback.** A part pops in with a short sound (`src/ui/sfx.js`), the 3D view follows, and a mistake shows
   on the part itself: a small marker with one plain sentence and, where the fix is plain, a "Fix it" button.
7. **Limits you can see.** Each room's fullness (the memory meter) is a bar on its tile, green to red; a part that
   won't fit says why in the palette.
8. **A guided start.** The maker's copies of the games first, each time it opens (README.md, "The opening"), then the
   tour that makes a tiny dungeon, a blank one, one of the games' own, or an example with a picture.
9. **Advanced keeps everything.** The top bar's menu switches to advanced mode: today's editor, the tree, every field.
   Nothing a maker can do now is lost, and both modes write the same project.
10. **A Zelda look, in our own hand: The temple and the map.** Friendly, bold and clear, with big targets, light and
    dark. A carved green stone frame edged in gold (the top bar, the palette's rail, the room strip) round old map
    vellum panels (mossy temple slate in dark), the room's plan with its own look's stone on a dark stage. Parts and
    items sit in slots, and what's chosen has the cursor's four gold corners; gold is for the one thing to do (Build,
    the map's + Room) and what's chosen, a green gem for Play, blue for what's linked. Titles are Almendra, a storybook
    face, the rest Alegreya Sans. The hints' light is a heart, a room's fullness a magic meter, a tip a message box.
    The mark is a moon over a stair of blocks, our own drawing (`icon.svg`). Motion answers what the maker did (a
    dialog rising and sinking, a part landing when put and fading when taken away, a tile coming in, a toast sliding),
    never idles, and stops for `prefers-reduced-motion`; the sounds (`src/ui/sfx.js`) keep step with it. The ease of
    the best level makers, but nothing of Nintendo's or any other game's: no art, characters, fonts, sounds, music,
    names or screens copied from Super Mario Maker or anything else, and no likeness of the game's Moon or mask. That's
    what we ship, and what shows until there's a ROM. Once the maker's own copy is chosen, their screen wears the
    game's own menus, letters, icons and sounds instead, all read live from it (README.md, "The game's look").

## The screen

    +--------------------------------------------------------------------------------------------------+
    | [=] My dungeon    [Undo] [Redo]    [Map] [Cutscenes]   (o) All good   [sound] [? Help]  [> Build]  |
    +---------+------------------------------------------------------------------------+---------------+
    | Ground  |                                                                        |               |
    | Things  |                  the room, from above, as big as it fits               |   3D peek     |
    | Enemies |                                                                        |  (swap, hide) |
    | Puzzles |       a chosen part's bubble; lines between what's connected           |               |
    | People  |                                                                        |               |
    | Boss    |                                                                        |               |
    | Doors   |                                                                        |               |
    | [parts] |                                                                        |               |
    +---------+------------------------------------------------------------------------+---------------+
    | [Entry  ###-] [Gallery #--] [Court ###] [Pool ##-] ...  [+ Room]                                   |
    +--------------------------------------------------------------------------------------------------+

- **Top bar.** The menu ([=], in four groups, each line a picture, its name and a few words, the keys on the right:
  New, Open, Save, Save as, Save as a ROM; Examples, The games' dungeons, Take the tour; Your project, Your copies of the
  games, Controls; Advanced mode, Light or dark, The menus' look, Sound), the project's name, Undo and Redo, Map, the hints light, the speaker, Help, Play, Build.
- **The palette.** Categories as pictures; the chosen one's parts as tiles (picture and name), recent parts first; Find a
  part (or the / key) finds one of any category by its name. Choose a part, then click (or drag) on the room to put it;
  Shift keeps putting; Escape stops.
- **Ground tools.** Floor (at a height: steps up and down), Raise, Lower, Pit, Water, Stairs, Slope, Wall, Exit (a way
  out, leading back where Link came in or where the maker picks), Eraser.
  The editor makes and reuses the room's letters; the maker never sees one.
- **The room.** The plan from above with pictures for things, drawn bold; the 3D peek beside it (**In 3D** makes it the
  big one, and it's built in just as the plan is; or hide it). A click on a part chooses it and opens its bubble.
- **A part's bubble.** Beside the chosen part: its few settings that matter, as pictures and plain choices (what a
  chest holds, small or big; which enemy; what a switch opens, with Connect), Copy (another just like it in hand; Ctrl+D,
  or Ctrl+C and Ctrl+V into another room), Turn, Delete, and "More" (advanced's inspector, for every field).
- **Room strip.** Each room as a tile: its name, a small picture of its floor, its fullness bar. A click goes there;
  "+ Room" adds one beside this one, joined by a door.
- **Map.** The dungeon from above: rooms dragged into place, a door drawn from one room's wall to the next, a lock put
  on it by connecting a key or a switch, the start point, and the doors in Termina that lead in.
- **Hints.** The check's problems as a count in the top bar; each in plain words on the part it's about.
- **Build.** Makes the game: how a new file of it begins, Save as a ROM (the whole game, for an emulator), Save a file to
  share (the patch), and Play right here.

## The words

| The format, and advanced mode | Simple mode |
| --- | --- |
| project | your project (its name) |
| scene (and its kind) | dungeon, or by its kind: dungeon, cave, town, field, house |
| room (grid, box) | room |
| way: door, shutter, boss door, hall, opening | door, bars, boss door, passage, opening |
| spawn | start point; where Link comes in |
| put, thing | part (in the palette), and each by its name: chest, pot, switch |
| thing (the general thing, `kind: "thing"`) | crystal (it spins or bobs; touching it heals, hurts or gives Rupees) |
| piece | scenery (column, arch, hut...) |
| cell, brush, letter, legend | (none: ground tools and heights) |
| height, ceiling | how high (steps), ceiling |
| event | "When... then..." (a rule, made by connecting) |
| flag, switch flag, chest flag, collectible flag | (none: connections; when it must be said, "remembered for good" or "until the Song of Time") |
| text, message | words (what it says) |
| talk | conversation |
| card | attack |
| a boss's health and pause | how hard it is: Easy, Normal, Hard; Custom when its numbers are none of them |
| place | a door in Termina (into your dungeon), a change in Termina |
| item (the project's) | item |
| patch, BPS | your game file; Save a file to share |
| the built ROM | a ROM (what emulators call it): Save as a ROM |
| the player's own ROM | your copy of the game |
| `begin`, `clock` | how your game begins; time goes by, or stands still |
| meter: heap, objects | room fullness |
| check, diagnostics | hints |
| (a guided start) | the tour, "Make your first dungeon", in steps ("2 of 7"); Show me (Help's spotlight on a tool) |

## Shared pieces (the contract, added to DESIGN.md's)

- **`src/mode.js`.** `useMode()`, `isSimple()`, `setMode()`; simple by default, kept in the browser; `?mode=` in the
  address wins for a visit.
- **Simple views.** A simple view registers through `src/views.js` at priority 20 with a match that answers only
  while `isSimple()`; advanced views stay at 10 and the schema form at 0. The shell's middle and inspector re-render
  when the mode changes.
- **`src/ui/art.js`.** `registerArt(name, svg)` and `Art`: each lane draws and registers the pictures of its parts,
  in its own folder (`art.js` there). Names: a part's kind (`chest`, `pot`, `enemy:<kind>`, `look:<name>`, `tool:<name>`,
  `ground:<name>`, `door:<kind>`, `attack:<kind>`, `use:<kind>`), so another lane can draw one it needs by name.
  A name can hold a slash (`gi:mask/GI_MASK_KEATON`). `registerArtSource(prefix, {View, image, fallback, has})` draws
  every name with a prefix another way (the game's models, from the maker's own ROM), over the drawings registered;
  `has(name)` says which it draws. `ArtImage` is a picture inside an SVG (the map's, the plan's lines).
- **`src/ui/sfx.js`.** `sfx("place" | "erase" | "pick" | "connect" | "undo" | "hint" | "open" | "done")`.
- **`src/ui/theme.css`.** Every colour is one of its variables, a part adds none of its own (the game's space drawn on
  the stage keeps the game's colours): the green stone frame (`--night`, `-2`, `-3`, `--night-line`, `--night-ink`, `-2`,
  `-3`, and `--night-good`, `-warn`, `-bad` for states on it), gold (`--gold`, `--gold-hi`, `--gold-deep`,
  `--gold-ink` on it, `--gold-soft`, `--gold-glow`), the stage (`--stage`) and dark glass over it (`--glass`,
  `--glass-line`, `--glass-ink`), vellum (`--bg`, `--panel`, `--surface`, `--sunk`, `--ink`..., `--line`...), the
  blue accent for words and thin lines on paper (`--accent`...), the type (`--title` for titles, `--display` and
  `--font` for the rest, `--type-*`), the grounds' grain (`--grain-stone`, `--grain-paper`), a slot and the cursor
  (`--slot`, `--slot-edge`, `--cursor`), Play's gem (`--gem`...), a note's dark (`--message`...), the radii
  (`--r-fine`, `--r-control`, `--r-card`, `--r-dialog`, `--r-pill`) and the motion (`--dur-press`, `--dur-quick`,
  `--dur-pop`, `--dur-panel`, `--ease-out`, `--ease-in`, `--ease-spring`; all instant with reduced motion).
- **`src/ui/motion.js`.** `useLeave(cls)`, a ref for a dialog's or a bubble's root: when it goes, an inert copy stays
  for its closing animation (`.ui-leaving` on a dialog's backdrop, `.wb-leaving` on a bubble). A drawer slides in by
  `.ez-drawer`; a wait shimmers by `ui-shimmer`.
- **`src/rooms/palette.js`.** `registerCategory` and `registerPart({id, category, label, art, tip, order,
  place(ctx), fits(ctx), shown(project, room)})`: every lane registers the parts it owns (make: ground, scenery,
  things, enemies; connect: doors, bars, the start point; characters: people, the boss, the project's items; the
  game's own things: platforms, traps, nature and more of the others), and the make lane's palette shows them.
  Categories: `ground`, `scenery`, `nature`, `things`, `platforms`, `traps`, `enemies`, `puzzles`, `doors`, `models`,
  `people`, `boss`, `items`. A category with a `panel` (a component given `{project, room, armed,
  onArm}`) shows it before its tiles, for more parts than tiles can show; `registerParts(prefix, make)` makes a
  part when an id with that prefix is asked for (`model:ID`).
- **`src/rooms/overlays.js`.** `registerRoomOverlay({id, order, component})`: drawn over the room's plan by the room
  view in both modes (a component returns nothing where it doesn't apply); the plan's `toScreen`, `toWorld`, `scale`,
  `watch(fn)` and `addLayer({id, draw})`.
- **Class names.** Each part's CSS classes carry its own prefix, so two parts never style each other's: the frame
  `ez-` and `es-`, and its tour `et-` (`src/easy/`), the room canvas `rc-` (`src/rooms/`), connections `wr-`, `wb-` and `wh-` and the
  simple map `em-` (`src/wires/`, `src/map/`), the models `md-` (`src/models/`), the characters `ch-` and the words' writer `bw-` (`src/people/`,
  `src/boss/`, `src/items/`, `src/text/`). A new part picks a prefix no other part uses.
- **No format change.** Simple mode writes the project format as it is (maker/schema/), so makerkit, the build and
  the checks don't change. A new app call (makerkit) is added only where simple mode can't do without one.
- **Tests.** The harness runs its own steps and the parts' tests in advanced mode (`url`, `&mode=advanced`); a
  simple-mode test loads `simpleUrl` and drives it by the mouse (`tests/easy-<lane>.js`).

## Round 1: four lanes at once

1. **frame:** the simple screen around the room: the top bar and its menu, the mode switch, the room strip with
   fullness bars, the hints light and plain hints, Build's dialog, the welcome (the game file, a blank dungeon or an
   example with a picture), help tips, the sound switch; the shell's words in simple mode. Owns `src/app/`,
   `src/ui/`, `main.js`, `index.html`, `test-editor.js` and a new `src/easy/` for the frame.
2. **make:** the room canvas in simple mode: the palette (categories, part tiles, recent), putting and moving parts,
   the ground tools with heights as steps (letters made and reused behind the scenes), the eraser, the parts' pictures
   on the plan, the 3D peek. Owns `src/rooms/` and the parts' art for ground, scenery, things and enemies.
3. **connect:** each part's bubble (its few settings as pictures and choices, More for the rest), connections drawn
   and made by a Connect gesture (the flags picked and freed for the maker), rules ("When... then...") made from
   connections, the dungeon map simplified (rooms moved, doors drawn between rooms, locks by connecting a key or a
   switch, the start point, the doors in Termina), and plain hints on the plan. Owns `src/map/`, a new `src/wires/`,
   the room overlays it registers, and the art for doors and connections.
4. **characters:** people, conversations, the boss, attacks, items and words in simple mode: looks as pictures (our
   own drawings), conversations as speech bubbles built by "says", "asks" and "gives" with no flags or names, the boss
   by difficulty and attacks as picture cards, items by what they do, words written in the game's box. Owns
   `src/people/`, `src/boss/`, `src/text/`, `src/items/` and their art.

## Round 2

The guided tour (a tiny dungeon in about seven steps), the welcome's polish, Help, one pass over every screen for the
same words, sizes and feel, and a "first-time maker" test: from nothing to a built dungeon with a locked door, a key in
a chest, an enemy and a boss, by the mouse alone, counted in clicks and timed.

- **tour** (the frame, `src/easy/tour.js`): "Make your first dungeon", seven steps from a blank dungeon to a built game
  file, each a card beside a spotlight that follows the maker and waits on the project (README.md, "Simple mode: the
  frame"); the welcome's first choice, Help's top and the menu offer it, and it goes on where it stopped. Help's
  how-tos in the tools' own names, each with Show me. The frame's polish: the strip lies down in a short window, Map
  stays Map where a view has its own way back, and a room's fullness says where every room starts.
  `tests/easy-tour.js` plays it by the mouse: 24 clicks and drags, about 15 seconds.
- **The first-time maker's test** (`tests/easy-first.js`): the dungeon above without the tour (a locked door, a key in
  a chest, an enemy and a boss, three rooms, built and saved), by the mouse alone: 20 clicks and about 5 seconds.

## Not now

Test-play in the editor (phase 5), sharing and a gallery, a touch-first layout (big targets now, so a tablet works
later).
