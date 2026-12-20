# The editor's libraries

Copied from their npm packages (registry.npmjs.org), as they are but for two changes: hooks.mjs imports
`./preact.mjs` where the package's imports `preact`, and OrbitControls.js `./three.module.js` where the package's
imports `three`, so no import map is needed. three 0.187.0's package has no minified build: its module build is
three.module.js and the three.core.js it imports, as they are.

| File | Package | Version | Its file | Licence |
| --- | --- | --- | --- | --- |
| preact.mjs | preact | 11.3.0 | dist/preact.mjs | MIT (LICENSE-preact) |
| hooks.mjs | preact | 11.3.0 | hooks/dist/hooks.mjs | MIT (LICENSE-preact) |
| htm.mjs | htm | 3.1.1 | dist/htm.module.js | Apache-2.0 (LICENSE-htm) |
| three.module.js | three | 0.187.0 | build/three.module.js | MIT (LICENSE-three) |
| three.core.js | three | 0.187.0 | build/three.core.js | MIT (LICENSE-three) |
| OrbitControls.js | three | 0.187.0 | examples/jsm/controls/OrbitControls.js | MIT (LICENSE-three) |
| fonts/fredoka-latin-wght.woff2 | @fontsource-variable/fredoka | 5.3.1 | files/fredoka-latin-wght-normal.woff2 | OFL-1.1 (LICENSE-fredoka) |
| fonts/fredoka-latin-ext-wght.woff2 | @fontsource-variable/fredoka | 5.3.1 | files/fredoka-latin-ext-wght-normal.woff2 | OFL-1.1 (LICENSE-fredoka) |

A newer version: `npm pack preact@VERSION htm@VERSION three@VERSION`, the same files copied and the same changes made,
this table updated. Fredoka, the display face (ui/theme.css's `@font-face`), is its package's two variable-weight
files, renamed and as they are, its LICENSE as LICENSE-fredoka; a newer one is `npm pack
@fontsource-variable/fredoka@VERSION`, the same two files and this table. The editor's modules import three.js from
`src/lib/three.js`, never from here.
