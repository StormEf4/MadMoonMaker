# Puzzles and connections

A puzzle in MadMoonMaker is a **connection**: a line from what makes something happen (a switch, a torch, a room
beaten, a chest opened) to what it changes (a door's bars, a chest appearing, a block, a crystal showing up). You
never set anything up by number: you connect two parts, and the maker does the rest.

## The puzzle parts

![Switch](art:switch) ![Torch](art:torch) ![Push block](art:block) ![Rule](art:rule)

**Puzzles** in the palette has the parts you connect.

### Switch

A floor switch Link steps on. Its bubble has its kind:

![Stays down](art:switch:once) ![Pops back](art:switch:hold) ![On and off](art:switch:toggle) ![Big](art:switch:big)

- **Stays down**: pressed once, it stays pressed.
- **Pops back**: pressed only while something stands on it. Put a push block on it to keep it down: a classic.
- **On and off**: each press turns it on or off.
- **Big**: only a heavy pound presses it (the bubble says which form of Link's can).

### Torch

A torch on a stand, **lit** or **unlit** at the start. Link lights an unlit one with a burning stick or a fire arrow.
Connect the torch to what lighting it opens; or connect a switch to the torch, and the switch lights it.

![Lit](art:torch:lit) ![Unlit](art:torch:unlit)

### Push block

A heavy block Link pushes along the floor: **Light** (anyone pushes it), **Heavy** or **Huge** (it takes one of Link's
strong forms; the bubble says which). Connect a switch to it, and the block **appears** or **goes away** when the
switch is pressed.

![Light](art:block:small) ![Heavy](art:block:medium) ![Huge](art:block:large)

### Rule

A **Rule** is a "When... then...": when Link stands on its spot, or when every enemy in a room is beaten, what it's
connected to happens. Its bubble is a little sentence you build: *when* (Link standing on the spot, and how big the
spot is; every enemy beaten), *then* (what it opens, a chime), and *once* or *every time*.

## Making a connection

1. Click the part that makes it happen (the switch, say). Its bubble opens.
2. Press **Connect**. What the switch can change in this room lights up, and so do the doors in its walls.
3. Click one: the bars, a chest, a block. A line now joins them, with an arrow at what it changes.

![What makes it happen](art:wire:cause) ![What it changes](art:wire:effect)

In the bubble each connection is a sentence, such as *Stepping on the switch opens the bars to Vault*. To take one
away, click the knob in the middle of its line and press **Cut** (or **Cut** beside its sentence in the bubble).

What can make something happen, and what it can change:

| Makes it happen | Can change |
| --- | --- |
| A switch | Bars, a chest appearing, a push block appearing or going away, a torch lit, a crystal showing up |
| A torch, lit | The same |
| The room's enemies all beaten (the *All beaten* badge) | Bars opening, a chest appearing |
| A chest opened | The same, through a rule the maker makes for you |
| A rule (Link on a spot) | The same |

When a plain connection can't say what you mean (a room beaten opening bars in another room, a chest opened, or two
switches into one door), the maker turns it into a rule for you, and its bubble says it as a sentence: *When every
enemy in Arena is beaten, the bars to Hall open and a chime plays.*

## Keys and locked doors

A small key in a chest and a door it opens are a connection of their own, made on the map: see
[Doors and the map](doors.md#locks-and-keys).

## Ideas

- Bars shut the player into a room until every enemy is beaten; a chest appears with the key.
- Two unlit torches; light both, and the way on opens.
- A switch that pops back, a push block across the room: push the block onto the switch to hold the bars open.
- A hidden chest that appears only when the player stands on a spot at the end of a narrow ledge.
