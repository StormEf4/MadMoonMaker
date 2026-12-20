# The emulator: where it came from

MadMoonMaker's test-play runs its game in the browser with EmulatorJS and the mupen64plus_next core, written into
this folder by `maker/web/emulator.py` from the npm registry's packages at these versions, each checked against its
pinned SHA-512 before anything of it is used:

- **@emulatorjs/emulatorjs@4.2.3** (GPL-3.0), from https://registry.npmjs.org/@emulatorjs/emulatorjs/-/emulatorjs-4.2.3.tgz, its SHA-512 (the registry's `dist.integrity`) `sha512-7z3qaA4LwyurhuGvdMUDF9xJpEbxC3SNy9+E9tSaOsRo8FCS2QXam/0k/lc9kqHWRFIlLKWahNjPAStyL0rFnw==`. Source: https://github.com/EmulatorJS/EmulatorJS
- **@emulatorjs/core-mupen64plus_next@4.2.3** (GPL-2.0), from https://registry.npmjs.org/@emulatorjs/core-mupen64plus_next/-/core-mupen64plus_next-4.2.3.tgz, its SHA-512 (the registry's `dist.integrity`) `sha512-HnnEXbOEpYxD7f2wUJQLxWUpEB0bT2kC56u5s7PLyj/xNI5ckQKka5+ay1QhU2fOv2BuPRwjjhlzmVJmk5e3hw==`. Source: https://github.com/EmulatorJS/mupen64plus-libretro-nx

EmulatorJS is a frontend for RetroArch in the browser; its N64 core is mupen64plus-next (libretro), built for the web
by EmulatorJS (https://github.com/EmulatorJS/build). In `data/cores/`, `mupen64plus_next-wasm.data` and `mupen64plus_next-legacy-wasm.data` are the
package's own 7z archives of the core (build.json, core.json, license.txt, mupen64plus_next_libretro.js, mupen64plus_next_libretro.wasm; the core's version 2.0.2,
built 2025-06-14T18:12:53+00:00), unpacked in the page by EmulatorJS's `compression/extract7z.js`.

## Licenses

- EmulatorJS: GPL-3.0, `EmulatorJS-LICENSE.txt` (the package's LICENSE).
- mupen64plus-next: GPL-2.0, `mupen64plus_next-LICENSE.txt` (the core's own `license.txt`, from its archive).

Their sources are the repositories above, at the tags of these versions.

## Our change

One: **no update check.** EmulatorJS's constructor (`data/src/emulator.js`) calls `checkForUpdates()` when it runs on
localhost or in debug, a fetch of `https://cdn.emulatorjs.org/stable/data/version.json`; that line is taken out, so the
emulator fetches nothing outside this folder. The line taken out:

    if (this.debug || (window.location && ["localhost", "127.0.0.1"].includes(location.hostname))) this.checkForUpdates();

Nothing else of EmulatorJS or the core is changed. `play.html` and `host.js` are MadMoonMaker's own (the host page:
EmulatorJS for one ROM, given by `postMessage`).
