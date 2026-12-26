# The Majora's Mask mod kit

A kit for making your own mod of **The Legend of Zelda: Majora's Mask** (N64, North American 1.0), built on the
[zeldaret/mm](https://github.com/zeldaret/mm) decompilation: a fresh checkout builds a ROM that **plays like the plain
game**, with the kit's machinery inside, ready for your own things. It's also the base of **MadMoonMaker**, the Zelda
maker, whose code is in [`maker/`](maker/README.md); this folder, `source/`, is the source of both, and the files at the
repository's root are the maker's built site.

What the kit gives a mod:

- **One command per new thing.** `tools/kit.py new-actor`, `new-item`, `new-scene`, `new-text`, `new-song`,
  `new-sfx`, `new-blade`, `new-body`... write the new thing's code from a template and its line in every list the
  game needs, so nothing is done by hand and nothing is forgotten.
- **Templates that keep the rules:** enemies, people (with talk, hours and shops), bosses (in the open or in a room),
  puzzles and events, props, minigames, solid pieces, models and skeletons.
- **Registries instead of edits to the game:** items in the pouch, blades, abilities, songs, sound effects, saved
  flags, developer tools, bodies on Link, things worn on his limbs, actors' traits. The game reaches the mod through
  one patch of hooks and a lifecycle dispatcher, never a new hook per feature.
- **Places without touching the game's rooms:** a line of the scene additions table puts an actor, an exit or a drop
  into any room; a scene of your own comes from the scene generator.
- **The boss kit:** arenas, health bars, title cards, strikes, grabs, cutscenes, continues and rewards
  ([docs/boss-kit.md](docs/boss-kit.md)).
- **Checks with no ROM** (`scripts/check.sh`: IDO and GCC compiles, the lists, the rules, memory budgets), a **play
  test** that boots the built ROM in an emulator and plays a route, and a **patcher** that ships your mod as a `.bps`
  patch (players bring their own ROM).

## Install

You need Ubuntu 24.04 (on Windows: WSL's Ubuntu 24.04) and **your own** Majora's Mask ROM, the North American (US)
1.0 release (`.z64`, sha1 `d6133ace5afaa0882cf214cf88daba39e266c078`). No ROM or game data is in this repository,
and nothing of the ROM ever goes into it.

```bash
git clone https://github.com/StormEf4/MadMoonMaker.git
cd MadMoonMaker/source
scripts/install.sh /path/to/your/majoras-mask-us.z64
```

That one command installs the build's packages, the patch maker ([Floating IPS](https://github.com/Alcaro/Flips),
`flips`) and the play test's emulator, checks your ROM and copies it into the decomp (`decomp/`, which git ignores),
sets up the decomp at the commit the kit is pinned to (`DECOMP_COMMIT`), builds the ROM (`out/mm-mod.z64`) and its
patch (`out/mm-mod.bps`), and plays it in the emulator: boot, a new file, the game's opening, Clock Town's four parts
and Termina Field. The first run takes 10 to 30 minutes; it ends with the play test's verdict. `--no-playtest` skips
the emulator and its play.

On Windows without a terminal, `Build-Windows.bat` builds the ROM through WSL (it installs Ubuntu the first time).

## A first thing

Every new thing starts from its `tools/kit.py` command, and every change ends with `scripts/check.sh`:

```bash
# An enemy on the kit's general names for fighting: its overlay from the template, its actor table line (saved into
# the patch), its traits row and a stand-in rig to animate
python3 tools/kit.py new-actor En_Bramble --kind enemy --about "a thorn bush that lashes out"

# Put it in a room of the game's: a place line, never an edit of the room (tools/kit.py room SCENE_X lists a room's
# spawns and actors, to pick a spot on its floor)
python3 tools/kit.py new-place add SCENE_CLOCKTOWER --room 0 --actor ACTOR_EN_BRAMBLE --pos X,Y,Z --rot 0,0,0 \
    --about "A bramble in South Clock Town"

scripts/check.sh      # must end with "All checks passed"
scripts/build.sh      # out/mm-mod.z64
scripts/playtest.sh   # the play test still passes
```

Each command prints what it wrote and what's left to do by hand. [docs/adding-things.md](docs/adding-things.md) has a
checklist for every kind of thing (an actor, a boss, an item, a song, a model, a scene, a quest...) and the whole kit
on one page.

## Everyday commands

```text
scripts/setup.sh       the decomp set up: the patch applied, the mod's files copied in (build.sh runs it)
scripts/build.sh       the ROM, out/mm-mod.z64, its .bps (when flips is installed) and the patcher, out/patcher/
scripts/check.sh       every check that needs no ROM; run it after every change
scripts/playtest.sh    the built ROM played in an emulator (--route normal; --frames for pictures, never shared)
scripts/trial.sh       a trial build: every template made into a test mod, in a throwaway copy
tools/kit.py --help    the kit's commands; tools/kit.py list <what> shows the mod's lists
tools/kit.py save-patch   after editing the game's own files in decomp/: saves them into patches/
```

The game's own files are changed only through `patches/0001-mod-hooks.patch`: edit them in `decomp/`, then
`tools/kit.py save-patch`. The mod's own code is in `src/`, which setup copies into the decomp.

## Sharing your mod

Never share a ROM. Share the patch: the build writes `out/mm-mod.bps` (with `flips`, which `scripts/install.sh`
builds) and the patcher beside it, `out/patcher/`. A player applies the `.bps` to their own
Majora's Mask ROM, with the patcher's page in a browser or with any BPS patcher such as
[Rom Patcher JS](https://www.marcrobledo.com/RomPatcher.js/). A mod that uses pieces of Ocarina of Time or Super
Mario 64 (`tools/kit.py new-foreign`) gets them filled by the patcher from the player's own ROMs of those games; the
kit itself has none. In a mod's own repository, with this folder's files at its root, the workflows in
`.github/workflows/` check every push and build the patch on demand ([docs/github-build.md](docs/github-build.md));
here, in a subfolder, GitHub runs none of them.

## Working with an AI

[CLAUDE.md](CLAUDE.md) is the kit's instructions file for an AI assistant (Claude Code reads it on its own): the
rules, each with a pointer to the section of the docs that is its home. Point any other assistant at it first.

## What's in the repository

```text
src/              the mod's own code, copied into the decomp by scripts/setup.sh: its actors (src/overlays/actors/)
src/code/         its modules in the game's code segment: the registries, the arbiters, the dispatcher
src/kit/          the overlay kits: pieces an actor includes (talking, schedules, the boss kit's pieces...)
tools/            the kit's commands (tools/kit.py), the generators, the checks and the play test (tools/playtest/)
tools/templates/  what tools/kit.py starts each new thing from
patches/          every change to the decomp's own files, one patch
spec/             the mod's lines in the ROM layout
assets/           the mod's text and music, and models (assets/models/)
docs/             how it works, adding things, the boss kit, building on GitHub
scripts/          install, setup, build, checks, the play test (rom/ is where your ROM goes, ignored by git)
maker/            MadMoonMaker, the Zelda maker: its runtime, makerkit, the app and its site (maker/HANDOFF.md)
```

The docs came with the kit from the mod it was first made for and keep its examples in plain words (the first, second
and third boss, the companion, the charm, the truck...): those aren't in this kit; the kit's pieces and the rules they
show are.

## The Zelda maker

The kit is the base of MadMoonMaker, the Zelda maker: an app for making dungeons of Majora's Mask without code, in the
browser, its site at https://stormef4.github.io/MadMoonMaker/. It's in `maker/`: [maker/HANDOFF.md](maker/HANDOFF.md)
is where to start (where it stands, setting up, testing, putting out the site), [maker/README.md](maker/README.md) its
runtime and makerkit, and `maker/web/editor/` the app.

## Credits

Built on the [zeldaret/mm](https://github.com/zeldaret/mm) decompilation project, whose
[documentation](https://github.com/zeldaret/mm/tree/main/docs) and [Discord](https://discord.zelda.deco.mp) are the best
places to learn how the game's code works. The game's characters, models, animations and music are Nintendo's and come
from your own copy of the game.
