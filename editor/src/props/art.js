// The maker's own marks for the game's own things that are only in the air, with no model of theirs to be drawn as (the
// wind, the weather, a sound: looks.js), and the drawings of the palette's kinds they brought (Platforms, Traps, Nature).
// Each a whole SVG on a 48 by 48 grid, in bold shapes with a dark outline, as rooms/art.js's.
import { registerArt } from "../ui/art.js";

const INK = "#1d2433";
const svg = (body) => `<svg viewBox="0 0 48 48" xmlns="http://www.w3.org/2000/svg" fill="none" stroke="${INK}" ` +
  `stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round">${body}</svg>`;
// A coloured line with the dark outline round it
const line = (d, colour, wide = 3.5) => `<path d="${d}" stroke-width="${wide + 4}"/><path d="${d}" stroke="${colour}" ` +
  `stroke-width="${wide}"/>`;
const drop = (x, y, k = 1) => `<path d="M${x} ${y}c${4 * k} ${6 * k} ${6 * k} ${8.5 * k} ${6 * k} ${12 * k}a${6 * k} ${6 * k} ` +
  `0 0 1 ${-12 * k} 0c0 ${-3.5 * k} ${2 * k} ${-6 * k} ${6 * k} ${-12 * k}Z" fill="#5fb4f0"/>`;
const star = (x, y, r, colour) => `<path d="M${x} ${y - r}L${x + r * 0.28} ${y - r * 0.28}L${x + r} ${y}L${x + r * 0.28} ` +
  `${y + r * 0.28}L${x} ${y + r}L${x - r * 0.28} ${y + r * 0.28}L${x - r} ${y}L${x - r * 0.28} ${y - r * 0.28}Z" fill="${colour}"/>`;
const rock = (x, y) => `<path d="M${x} ${y}l5 -5l7 1l4 6l-3 7l-8 1l-5 -4Z" fill="#8b7d6d"/><path d="M${x + 5} ${y - 1}l3 3" ` +
  `stroke-width="1.6"/>`;

const ART = {
  "prop:wind": svg(line("M5 17H29C36 17 36 7 29 7C26 7 24 9 24 11.5", "#cfe9ff") + line("M9 26H39C46 26 46 37 39 37C36 37 34 35 34 32.5",
    "#cfe9ff") + line("M5 35H24C29 35 29 43 24 43", "#9fd0f5")),
  "prop:falling_rocks": svg(`<path d="M10 4L16 17L22 9M29 3L33 20L42 11" stroke="#f08a4b" stroke-width="4"/>` + rock(8, 24) +
    rock(26, 30) + `<path d="M11 13L13 20M34 14L35 24" stroke="#ffd96a" stroke-width="2"/>`),
  "prop:weather": svg(line("M24 5V43M7.5 14.5L40.5 33.5M40.5 14.5L7.5 33.5", "#eaf6ff", 3) +
    line("M18.5 8L24 13L29.5 8M18.5 40L24 35L29.5 40M8 21L14.5 18.5L13 11.5M40 27L33.5 29.5L35 36.5M40 21L33.5 18.5L35 11.5M8 27L14.5 29.5L13 36.5",
      "#eaf6ff", 2.2)),
  "prop:sparkles": svg(star(17, 19, 13, "#fff0a8") + star(35, 11, 7, "#bfe6ff") + star(34, 34, 10, "#ffd0ec")),
  "prop:dripping_water": svg(`<path d="M5 4H43V9C38 9 38 13 34 13C30 13 31 9 27 9C22 9 22 14 17 14C12 14 13 9 5 9Z" fill="#8d95a3"/>` +
    drop(17, 19, 0.8) + drop(34, 25, 1)),
  "prop:spring": svg(`<path d="M4 31C4 23 44 23 44 31C44 41 4 41 4 31Z" fill="#8d95a3"/><path d="M9 31C9 26 39 26 39 31C39 37 9 37 9 31Z" ` +
    `fill="#5fb4f0" stroke-width="2"/><path d="M17 31q3 -2 6 0t6 0" stroke="#eaf6ff" stroke-width="2"/>` +
    line("M16 19q-4 -4 0 -7.5t0 -7.5M25 17q-4 -4 0 -7t0 -7M34 19q-4 -4 0 -7.5t0 -7.5", "#eaf6ff", 2)),
  "prop:sound": svg(`<path d="M7 30C10 30 10 25 10 20C10 14 14 11 18 11C22 11 26 14 26 20C26 25 26 30 29 30Z" fill="#f2c14e"/>` +
    `<path d="M14.5 30.5C14.5 36 21.5 36 21.5 30.5" fill="#d8993a"/>` + line("M32 15C35 19 35 25 32 29M38 10C43 17 43 27 38 34", "#eaf6ff", 2.4)),

  "cat:platforms": svg(`<path d="M5 24L24 15L43 24L24 33Z" fill="#8fcf74"/><path d="M5 24V31L24 40V33Z" fill="#9c7443"/>` +
    `<path d="M43 24V31L24 40V33Z" fill="#7d5a31"/><path d="M24 2L31 9H26.5V19H21.5V9H17Z" fill="#f2c14e" stroke-width="2"/>`),
  "cat:traps": svg(`<path d="M4 38H44V45H4Z" fill="#8d95a3"/><path d="M6 38L12 15L18 38ZM18 38L24 7L30 38ZM30 38L36 15L42 38Z" ` +
    `fill="#d9dfe8"/><path d="M24 7L30 38H24ZM12 15L18 38H12ZM36 15L42 38H36Z" fill="#a8b1bf" stroke-width="1.6"/>`),
  "cat:nature": svg(`<path d="M20.5 28H27.5V44H20.5Z" fill="#9c7443"/><path d="M24 3C32 3 37 8 36 14C42 16 43 26 36 29C32 33 16 33 12 29` +
    `C5 26 6 16 12 14C11 8 16 3 24 3Z" fill="#5fae52"/><path d="M18 13C20 10 24 9 27 10M14 22C17 19 21 19 23 21" stroke="#a9dd8f" stroke-width="2"/>`),
};
for (const [name, art] of Object.entries(ART)) registerArt(name, art);
