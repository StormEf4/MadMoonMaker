<!--
  MadMoonMaker 0.1.0's notes, for the GitHub release form of the site's repository (maker/FINISH.md, "Part 4, site").
  Title: "MadMoonMaker 0.1.0"; tag: v0.1.0. Paste everything below this comment, with https://SITE/ replaced by the
  site's address (https://<user>.github.io/MadMoonMaker/).
-->

# MadMoonMaker 0.1.0

The first release of **MadMoonMaker**: make your own dungeons for Majora's Mask, in your browser, with no coding, and
play them on your own copy of the game.

Start here: **[MadMoonMaker's site](https://SITE/)** (open the maker, play a dungeon, or read the manual).

## What it is

MadMoonMaker is a dungeon maker for Majora's Mask (the N64 game, US version). You build rooms on a grid, raise floors
and lay stairs, and fill them with chests, switches, torches, push blocks, enemies, people who talk, items of your
own and a boss. A line from a switch to a door is all a puzzle takes. When it's ready, MadMoonMaker puts it into the
game for you, and you play it.

What you share is a small game file of your dungeon alone (a patch). Anyone with their own copy of the game can play
it, right in their browser. For yourself, save the whole game as a ROM and play it in an N64 emulator.

## What's in 0.1.0

- **The maker**, with a simple mode for everyone (a palette of parts, a 3D view of the room as you build it, a map of
  your rooms and doors) and an advanced mode for every setting.
- **A guided tour**: your first dungeon in seven short steps, about five minutes.
- **Play right in the maker**: *Play this room* or *Play from the start*, in a few seconds, with the controls beside the
  game. Back to editing takes you back where you were.
- **Hints as you go**: the maker checks your dungeon after every change and says, in plain words, what to fix and where,
  with a meter for how full each room is.
- **The player's page**: give someone your game file, and they play it in the browser, or save a copy for their own
  emulator.
- **Every dungeon of both games**, thirty-two of them, read from your own copies and built again of the maker's own parts:
  open one, play it, change anything in it.
- **The game's own things to place**, more than ninety: lifts, boats, boulders, blade traps, ice, webs, trees, animals and
  more, each doing what it does in the game, and connected like any switch.
- **Save as a ROM**: a whole game that begins in your dungeon, in Clock Town or as Majora's Mask does, for an N64 emulator.
- **Your own controls**: two keyboard layouts and any key changeable, game pads, or the ones you've set in Rosalie's Mupen
  GUI.
- **Sample dungeons**, among them a finished one to play and take apart.
- **Room to grow**: up to 30 items of your own, each one able to lie in a chest for Link to open, 32 start points
  and ways in to each dungeon, and 119 things the game remembers for you.
- **The manual**: every part of the maker, step by step, and what to do when something goes wrong.

## What you need

- Your own copy of Majora's Mask, the US version for the N64, as a file of the whole game (`.z64`, `.n64` or `.v64`).
  MadMoonMaker checks it's the right one. It stays on your computer: it's never uploaded and never part of what you
  share.
- For Ocarina of Time's dungeons, creatures and things, your own copy of that game too (the US version, 1.0).
- A computer with an up-to-date browser (Chrome, Edge, Firefox or Safari). A mouse and a big screen make making
  easiest.
- An internet connection when the maker starts: it fetches its engine (about 10 MB) the first time, and your browser
  keeps it after that.

Nothing to install, no account.

## How to use it

1. Open the site and choose **Open the maker**.
2. Choose your copies of the games. Your browser keeps them, so next time one press is enough.
3. Take the tour, or start from a blank dungeon or a sample.
4. Build your rooms, and **Play** to try them as you go.
5. **Build**, then **Save as a ROM** for your emulator, or **Save a file to share**: that `.bps` file, your game file, is
   your dungeon alone.
6. Players open **Play a dungeon** on the site, choose their own copy of the game and your file, and play.

Your work is saved in your browser as you go; **Save** keeps a project file you can open again anywhere.

## Known limits

- Up to 4 dungeons (scenes) in one project, and up to 32 rooms and 48 doors in each: the game's save keeps track of
  only a few places beyond its own, and the game itself counts no more rooms or doors to a place. How much fits in
  one room is shown by its meter.
- Only the US version of the game (the first release of it, 1.0) works.
- A game that begins in Clock Town, or as Majora's Mask does, needs a door to your dungeon in the game's world (the
  manual's *Doors in Termina*). One that begins in your dungeon needs none.
- Playing in the browser needs a reasonably quick computer; on a slow one the game may run below full speed. The copy
  for your own emulator plays the same dungeon.
- The maker is made for a computer with a mouse and keyboard. The site and the manual read fine on a phone; making a
  dungeon on one is not yet comfortable.
- This is a first release: if a dungeon builds and the game stops while you play, the manual's *When something goes
  wrong* says what to try.

## Licenses

MadMoonMaker is built with free software: Pyodide (MPL-2.0), Preact (MIT), htm (Apache-2.0), three.js (MIT),
EmulatorJS (GPL-3.0) and its mupen64plus-next core (GPL-2.0). The site's **Licenses** page lists each one's version,
license text and source.

MadMoonMaker is a fan-made tool. It isn't made, endorsed or supported by Nintendo, and it doesn't come with any game:
you need your own copy, and what you make is played on it.
