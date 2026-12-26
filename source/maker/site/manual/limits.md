# Limits

The game runs on a machine from the 1990s, with a few megabytes of memory, so a dungeon can only be so big. The
maker keeps count for you, says when you're getting close, and says it in plain words before anything breaks.

## How big a project can be

| In a project | At most |
| --- | --- |
| Dungeons (or towns, fields or houses) | 4 |
| Rooms in a dungeon | 32 |
| Doors in a dungeon | 48 |
| Start points and ways in, in a dungeon | 32 |
| Changes to one of the game's own places (doors in Termina, things put there or taken away) | 64, and 16 of them doors |
| Items of your own | 30 |
| Bits of words | about 3,500 |
| Things the game remembers (what a conversation remembers, a boss's heart container taken) | 61 for good, and 58 more until time is turned back |

You'll rarely meet any of these. When you get near one, the hints light says so (*nearly as many rooms as the game
can hold*), and past it, Build says what to take away.

## How full a room is

![How full a room is](art:ui:hint-ok)

The bar on each room's picture in the strip is how much of the room's space your parts take. A new room's is empty.
Hover over it for the words.

- **Green**: plenty of room.
- **Amber**, past three quarters: nearly full. A few more parts and the game can't hold it.
- **Red**, past full: the game can't hold all that's in it. Take something out before you build.

### What fills a room

- **Each part** takes a little: enemies, people and the boss the most, then chests, torches and crystals; scenery and
  the ground take least.
- **Each different kind** of enemy, person or thing needs its own drawings and moves loaded. Five bats take less than
  a bat, a jelly, a plant, a spider and a crow. Use fewer kinds in a room, and more of each.
- **The room next door counts too.** While Link walks through a door, the game holds both rooms at once, so a room's
  bar counts its fullest neighbour. Two busy rooms side by side can be too full together; put a quiet room between
  them, or move a few parts across.
- **What appears later counts.** A boss's summoned enemies and its reward, a chest that appears: the maker counts them
  as if they were there all along.

### When a room is too full

- Take out a part or two, starting with enemies and people.
- Use fewer different kinds of enemy in that room.
- Move parts to a quieter room, or split one big busy room into two with **+ Room**.

## A whole dungeon

A few limits are the dungeon's, not a room's: how big its biggest rooms are together, and how much ground (floors,
walls, steps and slopes) the whole dungeon has. If the hints say *more ground than the game can hold*, make some rooms
simpler: fewer heights, fewer little steps and walls.
