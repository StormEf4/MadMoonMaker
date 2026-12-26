# Doors and the map

Rooms are joined by doors, and the **map** shows your whole dungeon from above: its rooms, the doors between them,
their locks, the start point, and the way in from the game's own world.

## Kinds of door

![Door](art:door:door) ![Bars](art:door:bars) ![Boss door](art:door:boss) ![Opening](art:door:opening)
![Passage](art:door:passage) ![Start point](art:start)

**Doors** in the palette puts a door on a wall where another room touches this one (a tip says so if there's no room
on the other side).

- **Door**: a wooden door.
- **Bars**: bars that slide open when something happens: connect a switch, a torch or the room's enemies beaten to
  them ([Puzzles and connections](puzzles.md)).
- **Boss door**: the way to the boss. Only the boss key opens it.
- **Opening**: an open doorway, with no door.
- **Passage**: a dark passage; the next room comes in as Link walks through.
- **Start point**: where Link comes in. A dungeon has one start point; putting it somewhere moves it there. Click it to
  choose what he begins with.

## What Link begins with

Link starts out as in a new game: three hearts, a sword and a shield. To change that, click the start point and press
**Choose** under *What he begins with* (it's in **Your project**, in the menu, too):

- his hearts, his magic and his Rupees;
- his sword and his shield, or none;
- his items and masks, the game's and your own, his bottles and what's in them, and the songs he knows;
- which three of them are on the C buttons.

**With everything** gives him all there is, handy for trying things out, and **As in a new file** goes back. Whatever he
doesn't begin with can be in your chests. An elemental arrow brings the bow and the magic it needs along with it.

If your game begins as Majora's Mask does, players come to your dungeon with what they've found by then, and only your
own test plays have what you choose here.

## The map

![The map](art:ui:map)

Press **Map** at the top. (On the map the same button takes you back to the room you were in.)

- **Move a room**: drag it. Rooms snap into place, and their doors follow.
- **Add a door**: drag from one room's wall to the room it touches.
- **Choose a door**: click it. Beside the map it says which rooms it joins, its kind, and what opens it.
- **The start point** is the green flag: drag it to another room.
- **Open a room**: double-click it.

Beside the map are the dungeon's own settings: its **name** (shown on its title card as Link comes in), what **kind**
of place it is (a dungeon, outdoors, or indoors: each has its own camera and sounds), and its **music**.

## Locks and keys

![Freely](art:lock:none) ![Small key](art:lock:key) ![Room beaten](art:lock:cleared) ![A switch](art:lock:switch)
![Boss key](art:lock:boss-key)

Choose a door on the map, and choose what opens it:

- **Freely**: it just opens.
- **Small key**: Link needs a small key. Each locked door takes one key.
- **Room beaten**: it opens once every enemy in the room is beaten.
- **A switch**: it opens when a switch is pressed (connect one in the room).
- **Boss key**: only for the boss door.

The map counts your keys for you: *2 locked doors, 2 keys: all good.* When they don't add up, it says so and offers
**Fix it**. Put small keys in chests (or on the floor) in rooms the player can reach before the door they open, and
the boss key in a big chest somewhere along the way.

## Doors in Termina: the way in

A game of yours can begin right in your dungeon, and then it needs no door: see
[How your game begins](sharing.md#how-your-game-begins). For one that begins in Clock Town, or as Majora's Mask does, your
dungeon has to be reachable from the game's own world: a player walks in through a door you put there.

The map's **Doors in Termina** list is where you add them:

1. Press **Add a door in Termina**: a door into your dungeon appears in the town where the game begins.
2. **Move** shows that place from above (drawn from your copy of the game): click the floor where the door should
   stand, and drag to turn it.
3. **Leaving the dungeon brings Link back out here**: tick it, and walking out of your dungeon's way out puts Link
   back at this door.

A project can have more than one dungeon (the strip's **New dungeon**), each with its own doors in Termina.
