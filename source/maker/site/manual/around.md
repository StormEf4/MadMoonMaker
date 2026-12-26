# Around the maker

The maker is one screen: the room you're making, as big as the window allows, with everything else around its edges.
Here's what's where.

## The screen

![Menu](art:ui:menu) ![Undo](art:ui:undo) ![Map](art:ui:map) ![Help](art:ui:help) ![Build](art:ui:build)

- **The top bar.** From the left: the menu ([[☰]]), your project's name (click it to change it), **Undo** and
  **Redo**, **Map** (your whole dungeon from above), the hints light (*All good*, or how many hints there are), the
  speaker (the maker's little sounds on or off), **Help**, **Play** and **Build**.
- **The palette**, down the left: the kinds of parts as pictures (Ground, Scenery, Nature, Things, Models, Enemies,
  Fighters, Traps, Platforms, Puzzles, Doors, People, Boss, Items). Choose one and its parts show as tiles, the ones you
  used last first. Hover over a tile for a one-line tip. **Find a part**, over the tiles, finds one of any kind by its
  name.
- **The room**, in the middle, from above. The parts you put are drawn as their pictures.
- **The 3D view**, in the corner: the room as the game will show it. **In 3D**, under the room, makes it big, and you
  can build in it just as you do from above; **From above** goes back.
- **The room strip**, along the bottom: each room of the dungeon as a small picture with its name and a bar for how
  full it is. Click one to go there. **+ Room** adds a room beside the one you're in, joined to it by a door. The
  dungeon's name beside the strip switches between the dungeons of your project, and **New dungeon** adds one.

## Putting, moving and taking away

1. Choose a kind of part in the palette, then a part.
2. Click the room where it goes. Hold [[Shift]] to put more than one; press [[Esc]] (or the part's tile again) to put
   it down.
3. Click a part you've put to choose it: its **bubble** opens beside it, with its few settings as pictures.
4. Drag a part to move it. [[Q]] and [[E]] turn it, and so does **Turn** in its bubble.
5. **Delete** in its bubble, the [[Delete]] key or the **Eraser** takes it away.
6. **Copy**, at the top of its bubble, picks up another one just like it, settings and all: click where it goes.
   [[Ctrl]] + [[D]] does the same. [[Ctrl]] + [[C]] keeps a copy for another room: go there and press [[Ctrl]] + [[V]].

All of it works in the big 3D view too: put, paint, drag and erase right on the floor you see.

A part that can't go where you click says why in a tip (*That's solid wall: put it on a floor*, *Something's already
there*).

### A part's bubble

Every bubble has the same few buttons at its foot:

- **Turn**: which way it faces.
- **Connect**, on a part that can make something happen (a switch, a torch, a chest, a room's enemies): see
  [Puzzles and connections](puzzles.md).
- **Delete**, with Undo in the note that pops up.
- **More**: every setting of the part, as advanced mode shows it. You'll rarely need it.

### Looking around the room

The mouse wheel zooms, and the zoom buttons under the room do too; [[F]] fits the whole room in view. To look around a
big room, drag with the right mouse button, or hold [[Space]] and drag. In 3D, a drag with the right button turns the
view round the room.

The **Room** button above the room has the room's own settings: its name, its size, a ceiling or open sky, and the
look of its floor and walls, all at once with a **Style** or one by one.

## Undo, and nothing to be afraid of

Everything you do can be undone, one step at a time: **Undo** and **Redo** in the top bar, or [[Ctrl]] + [[Z]] and
[[Ctrl]] + [[Shift]] + [[Z]] ([[⌘]] instead of [[Ctrl]] on a Mac). The maker never asks "are you sure?": when it takes
something away, a note pops up with **Undo** in it instead.

## Saving your work

The maker keeps your project in your browser as you work, so it's still there if you close the tab and come back on
the same computer and browser. To be safe, and to take it elsewhere, save it as a file:

- **Save** ([[Ctrl]] + [[S]]) and **Save as...** in the menu save your project as a `.json` file.
- **Open...** opens a project file you saved.

A project file is only your project: it has nothing of the game in it, so you can keep it anywhere and share it with
other makers.

Come back later and the maker opens your project on the room you were in, with a note saying where you are and what
might come next (and *Go on with the tour*, if you stopped it part way).

## The menu

| In the menu | What it does |
| --- | --- |
| New | A blank dungeon, an example, or the tour. The project you had is put away: its note says what opened, and its button (**Back to** and its name) brings your project back, in the room you were in. |
| Open..., Save, Save as... | Your project as a file. |
| Save as a ROM | The whole game with your dungeon in it, for an N64 emulator: see [Testing your dungeon](testing.md#a-rom-for-your-emulator). |
| Examples | Start from one of the ready-made projects. |
| The games' dungeons | Every dungeon of both games, to play and to change: see [The games' dungeons](index.md#the-games-dungeons). |
| Take the tour | The seven steps of [Your first dungeon](first-dungeon.md), with the maker showing you. If you stopped the tour part way, *Go on with the tour* picks it up where you were. |
| Your project | Its name, what it's about, where Link starts (with *Show me*), how its game begins, and whether time goes by in your dungeon or stands still. |
| Your copies of the games | Choose them, see that they're ready, or make your browser forget one. |
| Controls | The keys and the game pad for Play: see [The controls](testing.md#the-controls). |
| Advanced mode | Every setting of everything, for experts (below). |
| Light or dark | The maker's colours: light, dark, or as your computer is set. |
| The menus' look | With your copy of the game, the maker's windows, buttons, letters, icons and sounds are the game's own, read from your copy. Choose Majora's, Ocarina's (if you have a copy of that too) or Plain, the maker's own. |
| Sound | The maker's little sounds, on or off. |

## Help

**Help** in the top bar slides out over the right side of the room, which stays just as it was: the tour on top, then
short how-tos (put a part, raise the floor, connect a switch to a door, add a room, lock a door with a key, build and
play). Each how-to has **Show me**, which lights up the very thing it's talking about. At its foot is a link to this
manual. Its **×**, Help again or [[Esc]] puts it away.

## Advanced mode

The menu's **Advanced mode** shows the project the way it's stored: a tree of everything in it, and a form with every
setting of every part, including a few simple mode leaves out. Your project is the same in both modes, and you can
switch back and forth at any time (advanced mode's top bar has **Simple mode**). Most makers never need it.
