# MadMoonMaker

Make your own dungeons for Majora's Mask (the N64 game, US version), with the models, music, walls and dungeons of
Ocarina of Time too, in your browser, with no coding, and play them on your own copy of the games.

**Open it:** https://stormef4.github.io/MadMoonMaker/

**On Windows:** download this repository (Code, then Download ZIP), extract it, and double-click **`MadMoonMaker.exe`**.
There's nothing to install or run first. The first time, Windows may say it protected your PC: click More info, then Run
anyway.

This repository holds the whole maker: its site, as GitHub Pages serves it, and its source.

- **`source/`: the code.** The mod kit the maker is built on (its root) and the maker itself, in `source/maker/`: the
  editor, makerkit (the program that turns a project into a game file) and the runtime. To work on it, start with
  [`source/maker/HANDOFF.md`](source/maker/HANDOFF.md); for the kit alone, [`source/README.md`](source/README.md).
- **`MadMoonMaker.exe`** opens the site beside it as an app, in a window of its own (`source/maker/web/windows/`).
- **Everything else here is the built site**, written by `source/maker/web/make-site.py`. Don't edit it by hand: each
  release replaces it whole.
  - `index.html`: the front page. `editor/`: the maker. `play/`: the player's page (play a dungeon someone shared).
    `manual/`: the maker's manual. `licenses/`: the free software it's built with, each with its license and source.
  - `runtime.bps`: the patch the maker builds on (a player's own copy of the game is patched in their browser).
    `samples/`: the sample dungeons' project files.
  - `emulator/`: EmulatorJS and its mupen64plus-next core (GPL), unchanged but for one line; `emulator/SOURCES.md` says
    where their source is and what that line is.

Nothing of any game is in this repository: no ROM, no picture, no sound, no dungeon of a game's. The maker reads all of
it from your own copies, in your browser, and never uploads them.

MadMoonMaker is a fan-made tool. It isn't made, endorsed or supported by Nintendo, and it doesn't come with any game.
