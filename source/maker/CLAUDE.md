# MadMoonMaker (the Zelda maker)

- A dungeon maker for Majora's Mask and Ocarina of Time that anyone can use without code, on the mod kit in the folder above (`source/`, the
  kit's root). Where it stands, how to set up a fresh machine, the owner's decisions and what's left: maker/HANDOFF.md.
  The kit's own CLAUDE.md (`source/CLAUDE.md`) is the kit's rules, and they hold inside the maker's runtime too.
- Where things are written down. Each rule has one home: change a rule there, and here only its line.
  - maker/README.md: the runtime, makerkit, the project's format, the pool, checks and the meter, test-play;
  - maker/FINISH.md: phases 5 and 6, and the names the maker uses ("The names");
  - maker/web/editor/DESIGN.md: the editor's contract; EASY.md: simple mode; README.md: its files and parts;
  - maker/HANDOFF.md: where it stands, the decisions, setting up, testing, putting out the site.

## Before anything

- The ROM is the user's own (Majora's Mask, US 1.0). Never commit, publish, print or share it or anything read from
  it, nor a frame of the game: only patches (`.bps`) are published, and the site carries `runtime.bps` and
  `runtime.json`, never `runtime.z64`. Screenshots go to the project's files, never into a repository or the site.
  Never print `ROM_URL` or ask for it.
- The runtime is a build of the kit, never part of it: `maker/build-runtime.sh` puts it into a throwaway copy, and the
  kit's root stays the blank kit. `--check` runs the kit's checks inside the copy: they must pass. (maker/README.md,
  "Building the runtime")
- makerkit is Python's standard library only: the editor runs the very same code in Pyodide, and a project's patch
  from the browser is the command line's byte for byte (test-editor.js checks it). (maker/README.md)
- The project file is the format in `maker/schema/` (written from makerkit's tables by `python3 -m makerkit schema
  --write ../schema`, never by hand); every key makerkit reads is in it, and every sample keeps to it. Keep it free of
  anything only the N64 has: a PC export of the same file is planned. (maker/HANDOFF.md, "The owner's decisions")
- Players bring their own ROMs: the maker asks for them every time it opens, checks them in the browser and never uploads
  them. (maker/web/editor/README.md, "The opening")

## The editor

- Static ES modules with no build step (Preact and htm, three.js, Pyodide in a module worker), every outside file
  vendored or pinned by hash. A new dependency gets its line on the site's licenses page. (DESIGN.md, "The stack")
- A part registers its views and inspectors (`views.js`) and adds one import to `parts.js`; it keeps to its CSS
  prefix (EASY.md, "Shared pieces", its class names) and takes colours, radii and motion only from
  `src/ui/theme.css`'s variables. (DESIGN.md, "The contract (files under `src/`)")
- Simple mode is the default and speaks in plain words; advanced mode keeps every setting. (EASY.md)
- Each part has its test, `tests/<part>.js`, run by `test-editor.js`; a change to a part runs its test, a change to
  the shell or the store the whole suite. (maker/web/editor/README.md, "Testing")

## The look and the words

- MadMoonMaker's look is Zelda's kind of world in our own hand, "The temple and the map": a green stone frame edged in
  gold, old map vellum, slots with a gold cursor, Almendra for titles and Alegreya Sans for the rest. What we draw,
  write or publish (the site, the zip, the icon, sounds) has no art, sounds, names or screens of Nintendo's or Mario
  Maker's, and no likeness of the game's people, its Moon's face or Majora's Mask. The game's real models, and
  since Dec 23 its menus, letters, icons and sounds, show only where they're read live from the maker's own ROM, on
  their own screen; ours do for whoever presses Skip as it opens. (EASY.md, rule 10; web/editor/README.md, "The game's look")
- "Game file" is the `.bps` only; the built `.z64` is "a ROM" everywhere ("Save as a ROM"), and the player's own is
  "your copy of the game". (FINISH.md, "The names")
- Words a maker reads are plain, in sentence case, and name what happens ("Play from the start", "Save as a ROM").

## Testing and putting out

- After a change, run what it touches (maker/HANDOFF.md, "Testing"): makerkit, the unit tests and test_makerkit; a
  runtime change, `build-runtime.sh --check`, `maker/test.sh` and `maker/smoke.sh`; the editor, test-editor.js; a
  page, its test. `maker/test.sh` and `maker/smoke.sh` run alone.
- The site is rebuilt by `maker/web/make-site.py` and put at the repository's root, beside `source/`, on `main`
  (maker/HANDOFF.md, "Putting out the site"). The repository holds this maker only: no other maker's code goes into it,
  nor this one's into another's. It's public: nothing of a ROM, no frame of a game and nothing private goes in, on any
  branch.
