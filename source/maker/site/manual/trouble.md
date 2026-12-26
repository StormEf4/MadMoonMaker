# When something goes wrong

Most of the time the maker tells you itself, in plain words, with a way to put it right. Here's what it says and
what to do.

## The hints light

![All good](art:ui:hint-ok) ![Worth a look](art:ui:hint-warn) ![To fix](art:ui:hint-error)

The light in the top bar looks your dungeon over after every change:

- **All good**: nothing to fix.
- **Amber hints** are worth a look, but don't stop you building: a room nearly full, a key that might be out of reach.
- **Red hints** must be fixed before Build can make your game file.

Click the light for the list. Each hint says what's wrong, naming the room and the part (*A slope or stairs in Gallery
is too steep to walk up. Make it longer.*); click it to go straight there.

## On the part itself

In the room, a hint shows as a small marker on the part it's about, with one sentence. Where the fix is plain, the
marker has **Fix it**:

- a door locked with a small key, and no key anywhere: Fix it puts a chest with the key in it;
- a part outside the room's floor: Fix it moves it in;
- two rooms touching with no door between them: Fix it adds one.

A part waiting for something says what it waits for (*Nothing makes it show up yet: connect a switch to it*).

## When Build or Play says "a few things to fix first"

Build and Play look your dungeon over before they make anything. If something must be fixed, they list it in the same
plain words; click a line to go there, fix it, and press Build (or Play) again. Undo is always there if a fix wasn't
what you wanted.

## Your copy of the game isn't taken

*That file isn't Majora's Mask for the N64 (the US version)* means the file isn't the exact game MadMoonMaker is made
for. It needs the US version of the N64 game, as a file of the whole game: `.z64` (or `.n64` or `.v64`). Other
countries' versions, and versions for other machines, won't do.

Ocarina of Time is the same: the US version for the N64, the first one (1.0). It goes in its own place, beside Majora's
Mask's.

## The maker shows simple drawings, not the game's

You're on without your copies of the games: **Skip** was pressed as the maker opened, or none is chosen yet. Choose them
in the menu's **Your copies of the games** (or press **Use them** there, if your browser still has them).

## There are violet crystals in the dungeon

Each stands where someone or something of Ocarina of Time's would be (its walls and songs have others in their place, and
its creatures and bosses aren't there at all). Choose your copy of that game on the player's page (or in the maker) and
make the game again. See [Models](models.md#ocarina-of-times-too).

## The maker says "Getting ready" or "Not ready"

When it starts, the maker fetches its engine over the internet (the first time; your browser keeps it after that).
*Getting ready* is that happening. *Not ready* means it couldn't: check your internet connection and reload the page.
If it still won't start, try another up-to-date browser.

## The game stopped

If the game freezes or stops while you're playing, the play view says *The game stopped*. Your project is fine:
press **Back** (or **Back to editing**).

- Look at the room you were in. Is its fullness bar red, or amber? A room too full for the game is the most likely
  cause: take something out (see [Limits](limits.md)).
- Try again, with **Play from the start** or **Restart here**. A slow computer can stall the game for a moment.
- If it keeps happening in a room that isn't full, save your project file: it's everything anyone needs to find out
  why.

## The game doesn't show, or is very slow

The game and the 3D view need a browser that can draw in 3D (WebGL 2: any up-to-date Chrome, Edge, Firefox or Safari
has it). Close other busy tabs, and make sure your browser's hardware acceleration is on. If the keys do nothing, click
on the game first.

## Where did my work go?

- **Undo** brings back what you just did, a step at a time.
- Choosing **New**, **Open** or an example puts your project away, and the note that pops up has a button, **Back to** and
  its name, to bring it back.
- The maker keeps your project in this browser as you work. Clearing your browser's data, or using a private window,
  loses that copy: **Save** your project as a file now and then, and you'll always have it.
