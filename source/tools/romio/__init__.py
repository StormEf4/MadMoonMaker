"""
The readers of other games' ROMs: Ocarina of Time's (oot.py) and Super Mario 64's (sm64.py), for the pieces of
those games the mod's patcher fills into the player's ROM from their own copies (docs/how-it-works.md, "The readers of
other games' ROMs").

A shared reader, never a generator: it reads a ROM the user has, in memory, and gives numbers (offsets, sizes, counts,
sha1s) and programs of numbers (pack.py's copies and relocations). Nothing it reads from a ROM is ever written into the
repo, the patch or a published file: a reader's caller writes only derived numbers (a program, a header of #defines),
and prints only names, counts, offsets and hashes.

- rom.py: byte orders, what a ROM is (identify), the file table (dmadata) and a file decompressed;
- gbi.py: the display-list walkers, F3DEX2's and Fast3D's (every pointer word, every segment a list reads, its
  triangles; Fast3D's lights, carried from list to list);
- program.py: a piece's program (the fill's ops: copy, zero, reloc, put32), written, read, checked and applied;
- pack.py: the packer, which walks a piece from its roots and packs what it reaches into one buffer and its program;
- oot.py: Ocarina of Time (US 1.0)'s tables, scenes, rooms, collision, light settings, room shapes, skeletons, and the
  pieces the quest keeps (oot_names.py: the public decomp's names for its objects and scenes);
- sm64.py: Super Mario 64 (US)'s level scripts (the segments they load, the models they name), geo layouts (a body's
  animated parts, their parents, joints and lists), Mario's animation table and the sound banks' index (each sample's
  frames, book, loop and loop state in the ROM) (sm64_names.py: the names the designs checked).

The standard library only, and nothing else of the mod's but tools/fillkit.py (the patcher), whose Yaz0 and MIO0
decoders are the readers' too (rom.py), so the patcher's side and the readers share what they need.
"""
