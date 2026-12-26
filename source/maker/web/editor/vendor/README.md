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
| fonts/almendra-latin-700.woff2 | @fontsource/almendra | 5.3.1 | files/almendra-latin-700-normal.woff2 | OFL-1.1 (LICENSE-almendra) |
| fonts/almendra-latin-ext-700.woff2 | @fontsource/almendra | 5.3.1 | files/almendra-latin-ext-700-normal.woff2 | OFL-1.1 (LICENSE-almendra) |
| fonts/alegreya-sans-latin-400.woff2 | @fontsource/alegreya-sans | 5.3.1 | files/alegreya-sans-latin-400-normal.woff2 | OFL-1.1 (LICENSE-alegreya-sans) |
| fonts/alegreya-sans-latin-ext-400.woff2 | @fontsource/alegreya-sans | 5.3.1 | files/alegreya-sans-latin-ext-400-normal.woff2 | OFL-1.1 (LICENSE-alegreya-sans) |
| fonts/alegreya-sans-latin-500.woff2 | @fontsource/alegreya-sans | 5.3.1 | files/alegreya-sans-latin-500-normal.woff2 | OFL-1.1 (LICENSE-alegreya-sans) |
| fonts/alegreya-sans-latin-ext-500.woff2 | @fontsource/alegreya-sans | 5.3.1 | files/alegreya-sans-latin-ext-500-normal.woff2 | OFL-1.1 (LICENSE-alegreya-sans) |
| fonts/alegreya-sans-latin-700.woff2 | @fontsource/alegreya-sans | 5.3.1 | files/alegreya-sans-latin-700-normal.woff2 | OFL-1.1 (LICENSE-alegreya-sans) |
| fonts/alegreya-sans-latin-ext-700.woff2 | @fontsource/alegreya-sans | 5.3.1 | files/alegreya-sans-latin-ext-700-normal.woff2 | OFL-1.1 (LICENSE-alegreya-sans) |

A newer version: `npm pack preact@VERSION htm@VERSION three@VERSION`, the same files copied and the same changes made,
this table updated. The two faces (ui/theme.css's `@font-face`) are Almendra, the titles', and Alegreya Sans, everything
else's: their packages' files, renamed and as they are, each LICENSE as LICENSE-almendra and LICENSE-alegreya-sans; newer
ones are `npm pack @fontsource/almendra@VERSION @fontsource/alegreya-sans@VERSION`, the same files and this table. The
editor's modules import three.js from `src/lib/three.js`, never from here.
