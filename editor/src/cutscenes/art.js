// The cutscene maker's pictures (src/ui/art.js): the tracks' kinds, the shots, what people do, the screen's clips,
// the recipes and the film itself, the editor's own drawings on its 48 by 48 grid (nothing of the game's).
import { registerArt } from "../ui/art.js";

const S = (body) => `<svg viewBox="0 0 48 48" fill="none" stroke-linecap="round" stroke-linejoin="round">${body}</svg>`;
const INK = `stroke="#2b2450" stroke-width="2.4"`;
const camera = (fill = "#7f8cff") => `<rect x="7" y="16" width="25" height="18" rx="4" fill="${fill}" ${INK}/>
  <path d="M32 21l9-5v16l-9-5z" fill="${fill}" ${INK}/><circle cx="14" cy="12" r="4" fill="#d9dcff" ${INK}/>
  <circle cx="24" cy="12" r="4" fill="#d9dcff" ${INK}/>`;
const person = (x, y, fill = "#f2c14e", s = 1) => `<g transform="translate(${x} ${y}) scale(${s})">
  <circle cx="0" cy="-12" r="6" fill="${fill}" ${INK}/><path d="M-9 10c0-9 4-15 9-15s9 6 9 15z" fill="${fill}" ${INK}/></g>`;
const bubble = (fill = "#fffdf5") => `<path d="M7 9h34a4 4 0 0 1 4 4v15a4 4 0 0 1-4 4H22l-8 7v-7H7a4 4 0 0 1-4-4V13a4 4 0 0 1 4-4z"
  fill="${fill}" ${INK}/>`;

const ART = {
  "ct:film": S(`<rect x="5" y="10" width="38" height="28" rx="4" fill="#3c3572" ${INK}/>
    <path d="M5 16h38M5 32h38" stroke="#2b2450" stroke-width="2"/>
    ${[9, 17, 25, 33, 41].map((x) => `<rect x="${x - 2}" y="11.5" width="3" height="3" rx="1" fill="#f3c34d"/>
    <rect x="${x - 2}" y="33.5" width="3" height="3" rx="1" fill="#f3c34d"/>`).join("")}
    <path d="M20 19l10 5-10 5z" fill="#f3c34d" stroke="#2b2450" stroke-width="2"/>`),
  "ct:camera": S(camera()),
  "ct:words": S(bubble() + `<path d="M11 17h26M11 23h18" stroke="#5b3fc4" stroke-width="2.4"/>`),
  "ct:actor": S(person(24, 28, "#f2c14e") + `<path d="M36 38h8M38 34l5 4-5 4" stroke="#2b2450" stroke-width="2.4"/>`),
  "ct:screen": S(`<rect x="5" y="9" width="38" height="28" rx="4" fill="#15122b" ${INK}/>
    <rect x="5" y="9" width="19" height="28" rx="4" fill="#f3c34d" ${INK}/><path d="M18 42h12" ${INK}/>`),
  "ct:sound": S(`<path d="M18 33V11l20-4v22" ${INK}/><circle cx="13" cy="34" r="5.5" fill="#5cf2b0" ${INK}/>
    <circle cx="33" cy="30" r="5.5" fill="#5cf2b0" ${INK}/>`),
  "ct:link": S(person(24, 30, "#3ddc84", 1.3)),
  "ct:person": S(person(24, 30, "#f2c14e", 1.3)),
  // The shots
  "ct:still": S(camera() + `<path d="M8 40h32" stroke="#2b2450" stroke-width="2.4" stroke-dasharray="3 4"/>`),
  "ct:move": S(`<g transform="translate(-2 2) scale(0.8)">${camera()}</g>
    <path d="M32 40c4-3 7-6 9-11M37 29l4 0 1 4" stroke="#5b3fc4" stroke-width="2.6"/>`),
  "ct:orbit": S(`<ellipse cx="24" cy="30" rx="18" ry="8" stroke="#5b3fc4" stroke-width="2.6"/>
    <circle cx="24" cy="30" r="4" fill="#f3c34d" ${INK}/><g transform="translate(26 0) scale(0.5)">${camera()}</g>
    <path d="M8 26l-2 5 5 1" stroke="#5b3fc4" stroke-width="2.6"/>`),
  "ct:follow": S(person(30, 30, "#3ddc84") + `<g transform="translate(0 14) scale(0.5)">${camera()}</g>
    <path d="M18 36h6" stroke="#2b2450" stroke-width="2.4" stroke-dasharray="2 3"/>`),
  "ct:face": S(`<circle cx="24" cy="24" r="16" fill="#f2c14e" ${INK}/><circle cx="18" cy="21" r="2.2" fill="#2b2450"/>
    <circle cx="30" cy="21" r="2.2" fill="#2b2450"/><path d="M18 30c4 3 8 3 12 0" ${INK}/>
    <path d="M4 10V4h6M38 4h6v6M44 38v6h-6M10 44H4v-6" stroke="#5b3fc4" stroke-width="2.6"/>`),
  "ct:two": S(person(15, 30, "#3ddc84") + person(33, 30, "#f2c14e") +
    `<path d="M3 8V3h6M39 3h6v5M45 40v5h-6M9 45H3v-5" stroke="#5b3fc4" stroke-width="2.4"/>`),
  // What people do
  "ct:walk": S(person(18, 28, "#f2c14e") + `<path d="M30 30h12M37 25l5 5-5 5" stroke="#5b3fc4" stroke-width="2.8"/>`),
  "ct:turn": S(person(24, 30, "#f2c14e") + `<path d="M10 14a16 16 0 0 1 28 0M38 8v6h-6" stroke="#5b3fc4" stroke-width="2.6"/>`),
  "ct:face-to": S(person(14, 30, "#f2c14e") + `<circle cx="38" cy="26" r="5" fill="#f3c34d" ${INK}/>
    <path d="M22 22h9" stroke="#5b3fc4" stroke-width="2.6" stroke-dasharray="2 3"/>`),
  "ct:place": S(person(30, 30, "#f2c14e") + `<path d="M6 34c2-14 8-20 14-20" stroke="#5b3fc4" stroke-width="2.6"
    stroke-dasharray="3 3"/><path d="M8 40h32" ${INK}/>`),
  "ct:act": S(person(24, 30, "#3ddc84") + `<path d="M8 10l4 4M40 10l-4 4M24 4v5" stroke="#f3c34d" stroke-width="3"/>`),
  // The rig: a jointed figure, its joints dots, an arm raised, a key's diamond
  "ct:pose": S(`<path d="M24 14v13M24 27l-6 12M24 27l6 12M24 17l-8 7M24 17l7-8" stroke="#2b2450" stroke-width="3"/>
    <circle cx="24" cy="9" r="4.5" fill="#f2c14e" ${INK}/>
    ${[[24, 17], [16, 24], [31, 9], [24, 27], [18, 39], [30, 39]].map(([x, y]) => `<circle cx="${x}" cy="${y}" r="2.6"
    fill="#7f8cff" stroke="#2b2450" stroke-width="1.6"/>`).join("")}
    <path d="M40 22l4 4-4 4-4-4z" fill="#f3c34d" stroke="#2b2450" stroke-width="1.8"/>`),
  // The puppet studio: a doll on its stand, its joints pins; and a camera's shutter
  "ct:puppet": S(`<path d="M8 43h32" ${INK}/><path d="M24 42V28" stroke="#9a8f7a" stroke-width="3"/>
    <path d="M24 17v11M24 28l-7 9M24 28l8 8M24 19l-9 2-4-7M24 19l9 3 5-5" stroke="#2b2450" stroke-width="6"/>
    <path d="M24 17v11M24 28l-7 9M24 28l8 8M24 19l-9 2-4-7M24 19l9 3 5-5" stroke="#e0c48f" stroke-width="3"/>
    <circle cx="24" cy="10" r="6" fill="#e0c48f" ${INK}/>
    ${[[15, 21], [33, 22], [24, 28], [17, 37], [32, 36]].map(([x, y]) => `<circle cx="${x}" cy="${y}" r="2.2"
    fill="#f3c34d" stroke="#2b2450" stroke-width="1.4"/>`).join("")}`),
  "ct:snap": S(`<path d="M6 15h9l3-5h12l3 5h9a3 3 0 0 1 3 3v19a3 3 0 0 1-3 3H6a3 3 0 0 1-3-3V18a3 3 0 0 1 3-3z"
    fill="#7f8cff" ${INK}/><circle cx="24" cy="27" r="9" fill="#d9dcff" ${INK}/><circle cx="24" cy="27" r="4"
    fill="#2b2450"/><circle cx="38" cy="20" r="1.8" fill="#f3c34d"/>`),
  "ct:moves": S(`<path d="M25 15l-4 12M21 27l-9 8M21 27l7 5-2 9M24 18l-10 1M24 18l8 7" stroke="#2b2450" stroke-width="3.4"/>
    <circle cx="27" cy="9" r="5" fill="#f2c14e" ${INK}/><path d="M36 8l2 4 4 2-4 2-2 4-2-4-4-2 4-2z" fill="#f3c34d"
    stroke="#2b2450" stroke-width="1.6"/><path d="M4 21h6M3 27h5" stroke="#5b3fc4" stroke-width="2.6"/>`),
  // The screen
  "ct:fade_out": S(`<rect x="5" y="9" width="38" height="28" rx="4" fill="#15122b" ${INK}/>
    <path d="M10 32l28-18" stroke="#f3c34d" stroke-width="2.6"/>`),
  "ct:fade_in": S(`<rect x="5" y="9" width="38" height="28" rx="4" fill="#eeeaf8" ${INK}/>
    <path d="M10 14l28 18" stroke="#5b3fc4" stroke-width="2.6"/>`),
  "ct:flash": S(`<path d="M26 4L12 27h11l-3 17 16-25H25z" fill="#fffbe0" ${INK}/>`),
  "ct:shake": S(`<rect x="12" y="12" width="24" height="20" rx="3" fill="#7f8cff" ${INK}/>
    <path d="M5 14l3 3-3 3 3 3-3 3M43 14l-3 3 3 3-3 3 3 3" stroke="#5b3fc4" stroke-width="2.4"/>`),
  "ct:quake": S(`<path d="M4 34l8-4 6 5 7-7 6 6 8-5 5 3" ${INK}/><path d="M4 40h40" ${INK}/>
    <path d="M14 22l3-8 3 8M28 20l3-8 3 8" fill="#e0c48f" ${INK}/>`),
  "ct:music": S(`<path d="M18 33V11l20-4v22" ${INK}/><circle cx="13" cy="34" r="5.5" fill="#f3c34d" ${INK}/>
    <circle cx="33" cy="30" r="5.5" fill="#f3c34d" ${INK}/>`),
  "ct:silence": S(`<path d="M18 33V11l20-4v22" ${INK}/><circle cx="13" cy="34" r="5.5" fill="#d2cbe6" ${INK}/>
    <circle cx="33" cy="30" r="5.5" fill="#d2cbe6" ${INK}/><path d="M6 6l36 36" stroke="#b3261e" stroke-width="3"/>`),
  "ct:sfx": S(`<path d="M8 19h7l10-8v26l-10-8H8z" fill="#5cf2b0" ${INK}/>
    <path d="M31 17c3 4 3 10 0 14M36 12c6 7 6 17 0 24" ${INK}/>`),
  // What starts it
  "ct:spot": S(`<ellipse cx="24" cy="36" rx="17" ry="6" fill="#f3c34d" ${INK}/>` + person(24, 28, "#3ddc84")),
  "ct:enter": S(`<path d="M10 42V8h22v34" fill="#e0c48f" ${INK}/><path d="M4 42h40" ${INK}/>` + person(30, 32, "#3ddc84")),
  "ct:door": S(`<path d="M12 42V12a12 12 0 0 1 24 0v30z" fill="#d99a5b" ${INK}/><circle cx="31" cy="28" r="2" fill="#2b2450"/>
    <path d="M6 42h36" ${INK}/>`),
  // The recipes
  "ct:reveal": S(`<ellipse cx="24" cy="32" rx="19" ry="8" stroke="#5b3fc4" stroke-width="2.6"/>
    <path d="M10 32V18h28v14" fill="#e0c48f" ${INK}/><g transform="translate(28 0) scale(0.45)">${camera()}</g>`),
  "ct:speaks": S(`<g transform="translate(0 4) scale(0.6)">${bubble()}</g>` + person(32, 32, "#f2c14e")),
  "ct:talk": S(person(13, 32, "#3ddc84") + person(35, 32, "#f2c14e") + `<g transform="translate(14 0) scale(0.42)">${bubble()}</g>`),
  "ct:look": S(`<g transform="translate(0 4) scale(0.55)">${camera()}</g><path d="M22 18l14 8" stroke="#5b3fc4"
    stroke-width="2.6" stroke-dasharray="3 3"/><path d="M36 22l6 10H30z" fill="#f3c34d" ${INK}/>`),
  "ct:arrival": S(`<path d="M4 40h40" ${INK}/><path d="M24 6l3 9 9 0-7 6 3 9-8-5-8 5 3-9-7-6 9 0z" fill="#f3c34d" ${INK}/>
    <path d="M6 32l4-3 4 3 4-3M30 32l4-3 4 3 4-3" stroke="#5b3fc4" stroke-width="2.4"/>`),
  "ct:surprise": S(person(24, 32, "#3ddc84") + `<path d="M24 3v8M14 6l3 6M34 6l-3 6" stroke="#f3c34d" stroke-width="3"/>`),
  "ct:black": S(`<rect x="5" y="9" width="38" height="28" rx="4" fill="#15122b" ${INK}/>
    <circle cx="24" cy="23" r="7" fill="#f3c34d" stroke="#2b2450" stroke-width="2"/>
    <circle cx="27" cy="21" r="6" fill="#15122b"/>`),
  "ct:blank": S(`<rect x="6" y="10" width="36" height="28" rx="4" fill="#f8f6fd" ${INK}
    stroke-dasharray="4 3"/><path d="M24 17v14M17 24h14" stroke="#5b3fc4" stroke-width="3"/>`),
};

for (const [name, svg] of Object.entries(ART)) registerArt(name, svg);
