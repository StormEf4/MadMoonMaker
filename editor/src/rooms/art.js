// The make lane's pictures (EASY.md, "Shared pieces": src/ui/art.js): the ground tools, the eraser, the scenery, the
// things, the enemies and the palette's categories, each a whole SVG on a 48 by 48 grid. The editor's own drawings:
// simple symbols in bold shapes with a dark outline and fixed colours (light enough to read on the dark panels too),
// nothing of the game's or of any other game's. Names:
//   ground:floor, ground:raise, ground:lower, ground:pit, ground:water, ground:stairs, ground:slope, ground:wall,
//   ground:exit, tool:eraser, tool:choose; piece:<kind> (column, broken_column, block, wall, arch, stairs, spire,
//   hut); the things by their kind (chest, pot, crate, sign, torch, block, switch, pickup, thing); enemy:<kind> (keese,
//   chuchu, deku_baba, mini_baba, skulltula, guay); cat:<id> for every category of the palette (the other lanes draw
//   only their parts).
import { registerArt } from "../ui/art.js";

const INK = "#1d2433";
// (the root's stroke is every shape's outline unless it says otherwise)
const svg = (body) => `<svg viewBox="0 0 48 48" xmlns="http://www.w3.org/2000/svg" fill="none" stroke="${INK}" ` +
  `stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round">${body}</svg>`;

// The ground's slab, seen from above at an angle: its top (a diamond), its left and its right sides
const SAND = ["#d8c08a", "#a88d5a", "#bea270"];
function slab(dy = 0, top = SAND[0], extra = "", deep = 7) {
  const y = (v) => v + dy;
  return `<path d="M6 ${y(24)}L24 ${y(33)}V${y(33 + deep)}L6 ${y(24 + deep)}Z" fill="${SAND[1]}"/>` +
    `<path d="M24 ${y(33)}L42 ${y(24)}V${y(24 + deep)}L24 ${y(33 + deep)}Z" fill="${SAND[2]}"/>` +
    `<path d="M6 ${y(24)}L24 ${y(15)}L42 ${y(24)}L24 ${y(33)}Z" fill="${top}"/>${extra}`;
}

const ART = {
  // ------------------------------------------------------------------------------------------------- the ground tools
  "ground:floor": svg(slab(0, SAND[0], `<path d="M15 19.5L33 28.5M33 19.5L15 28.5" stroke-width="1.6" stroke="#7d6740"/>`)),
  "ground:raise": svg(slab(6) + `<path d="M24 2L34 12H28.5V20H19.5V12H14Z" fill="#46c46e"/>`),
  "ground:lower": svg(slab(6, SAND[0], `<path d="M15 30L24 25.5L33 30L24 34.5Z" fill="#8a7450" stroke-width="1.8"/>`) +
    `<path d="M24 26L34 16H28.5V4H19.5V16H14Z" fill="#f08a4b"/>`),
  "ground:pit": svg(slab(0, SAND[0], `<path d="M13 24L24 18.5L35 24L24 29.5Z" fill="#0b0d10"/>` +
    `<path d="M13 24L24 18.5L35 24" stroke="#c4483f" stroke-width="2"/>`)),
  "ground:water": svg(slab(0, "#4a9be8", `<path d="M13 22.5q2.5-2 5 0t5 0M22 27q2.5-2 5 0t5 0M25 19q2.5-2 5 0" ` +
    `stroke="#eaf5ff" stroke-width="2"/>`)),
  "ground:stairs": svg(`<path d="M5 42V34H14V26H23V18H32V10H43V42Z" fill="${SAND[0]}"/>` +
    `<path d="M5 34H14M14 26H23M23 18H32M32 10H43" stroke="#7d6740" stroke-width="1.4"/>` +
    `<path d="M9 30V22M19 22V14M28 14V6" stroke="#2f9a57" stroke-width="2.4"/>` +
    `<path d="M6.5 24.5L9 22L11.5 24.5M16.5 16.5L19 14L21.5 16.5M25.5 8.5L28 6L30.5 8.5" stroke="#2f9a57" stroke-width="2.4"/>`),
  "ground:slope": svg(`<path d="M5 42L43 12V42Z" fill="#b7c98a"/>` +
    `<path d="M17 36L33 23.5M27.5 23L33 23.5L32 29" stroke="#2f7a46" stroke-width="2.6"/>`),
  "ground:wall": svg(`<path d="M5 10H43V40H5Z" fill="#9aa1ad"/>` +
    `<path d="M5 20H43M5 30H43M18 10V20M32 10V20M11 20V30M25 20V30M38 20V30M18 30V40M32 30V40" stroke-width="2"/>`),
  "ground:exit": svg(slab(8, SAND[0], `<path d="M13 32L24 26.5L35 32L24 37.5Z" fill="#f2c14e" stroke-width="2"/>`) +
    `<path d="M17 27L29 15L25 11H39V25L35 21L23 33Z" fill="#f2c14e"/>`),
  "tool:eraser": svg(`<path d="M14 22L24 12L34 22L24 32Z" fill="#4f8fe6"/><path d="M4 32L14 22L24 32L14 42Z" ` +
    `fill="#f48fb1"/><path d="M28 42H44" stroke-width="2.4"/>`),
  "tool:choose": svg(`<path d="M13 6V36L20.5 29L25.5 41L31 38.5L26 27H36Z" fill="#ffffff"/>`),

  // ------------------------------------------------------------------------------------------------- the scenery
  "piece:column": svg(`<path d="M11 38H37V44H11ZM11 5H37V11H11Z" fill="#b3a584"/><path d="M15 11H33V38H15Z" ` +
    `fill="#d6c9a8"/><path d="M20 14V35M24 14V35M28 14V35" stroke="#9c8f70" stroke-width="1.6"/>`),
  "piece:broken_column": svg(`<path d="M9 38H35V44H9Z" fill="#b3a584"/><path d="M13 38V20L16 17L19 21L23 14L26 19` +
    `L31 15V38Z" fill="#d6c9a8"/><path d="M18 25V35M22 23V35M26 23V35" stroke="#9c8f70" stroke-width="1.6"/>` +
    `<path d="M33 33L41 29L46 35L39 40Z" fill="#c2b490"/>`),
  "piece:block": svg(`<path d="M7 16L22 9L41 15L26 22Z" fill="#e0d4b4"/><path d="M7 16L26 22V41L7 34Z" fill="#bfb18e"/>` +
    `<path d="M26 22L41 15V33L26 41Z" fill="#a39573"/><path d="M13 23L17 28L15 32M33 22L35 27" stroke-width="1.6"/>`),
  "piece:wall": svg(`<path d="M4 42V18H9V12H15V20H21V9H28V21H34V15H40V25H44V42Z" fill="#c4b693"/>` +
    `<path d="M4 31H44M4 36.5H44M12 31V36.5M22 31V36.5M32 31V36.5M17 36.5V42M27 36.5V42M37 36.5V42M10 25.5H38" ` +
    `stroke="#8c7f60" stroke-width="1.6"/>`),
  "piece:arch": svg(`<path d="M5 44V19C5 9 14 4 24 4C34 4 43 9 43 19V44H32V21C32 16 28.5 13 24 13C19.5 13 16 16 16 ` +
    `21V44Z" fill="#d6c9a8"/><path d="M21 4.2H27L26 13H22Z" fill="#b3a584" stroke-width="2"/>` +
    `<path d="M5 34H16M32 34H43M5 25H16M32 25H43" stroke="#9c8f70" stroke-width="1.6"/>`),
  "piece:stairs": svg(`<path d="M4 43V36H13V29H22V22H31V15H40V43Z" fill="#d6c9a8"/>` +
    `<path d="M40 15L44 12V40L40 43Z" fill="#a39573"/><path d="M4 36H13L17 33M13 29H22L26 26M22 22H31L35 19M31 15H40" ` +
    `stroke="#8c7f60" stroke-width="1.6"/>`),
  "piece:spire": svg(`<path d="M24 3L35 44H13Z" fill="#c9b994"/>` +
    `<path d="M20.5 16L28 13M18 25L31 20.5M15.5 34.5L33.5 28.5M14 41L35 36" stroke="#8c7f60" stroke-width="2"/>`),
  "piece:hut": svg(`<path d="M9 26H39V43H9Z" fill="#c99a5f"/><path d="M4 28L24 6L44 28Z" fill="#8f6b3e"/>` +
    `<path d="M20 43V33C20 30.5 22 29 24 29C26 29 28 30.5 28 33V43Z" fill="#3b2a1a"/>` +
    `<path d="M12 18L18 21M30 21L36 18M17 13L23 16" stroke="#5e4424" stroke-width="1.6"/>`),
  "piece:statue": svg(`<path d="M9 39H39V45H9Z" fill="#a39573"/><path d="M14 39L18 22C16 19 17 16 19 14C19 8 21 4 26 3` +
    `C29 7 30 10 29 14C32 16 32 19 30 22L34 39Z" fill="#c4b693"/><path d="M20.5 14C20.5 10 23 8 25 8C27 9 28 12 27.5 14` +
    `C26 17 22 17 20.5 14Z" fill="#4a4234"/><path d="M24 20V39M20 23H28" stroke="#d8ae4c" stroke-width="2.6"/>`),
  "piece:obelisk": svg(`<path d="M12 38H36V44H12Z" fill="#b3a584"/><path d="M17 38L20 11L24 3L28 11L31 38Z" ` +
    `fill="#d6c9a8"/><path d="M20 11H28M23 16H26M22.5 21L26 23M22 28H26M25 32L22 34" stroke="#8c7f60" stroke-width="1.6"/>`),
  "piece:pedestal": svg(`<path d="M8 38H40V44H8ZM8 12H40V19H8Z" fill="#c4b693"/><path d="M13 19H35V38H13Z" ` +
    `fill="#d6c9a8"/><path d="M17 28C19 23 22 23 24 28C26 33 29 33 31 28C29 23 26 23 24 28C22 33 19 33 17 28Z" ` +
    `stroke="#8c7f60" stroke-width="1.6"/>`),
  "piece:fountain": svg(`<path d="M4 32H44L40 44H8Z" fill="#b3a584"/><path d="M8 32C8 28 40 28 40 32C40 35 8 35 8 32Z" ` +
    `fill="#6cb8dc"/><path d="M22 31V19H26V31Z" fill="#c4b693"/><path d="M13 14H35L30 20H18Z" fill="#d6c9a8"/>` +
    `<path d="M14 16C10 18 10 24 11 30M34 16C38 18 38 24 37 30M24 13V5M20 8C21 5 23 4 24 5C25 4 27 5 28 8" ` +
    `stroke="#6cb8dc" stroke-width="2.4"/>`),
  "piece:well": svg(`<path d="M9 28H39V43H9Z" fill="#b3a584"/><path d="M9 35H39M16 28V35M25 28V35M33 28V35M20 35V43M29 ` +
    `35V43" stroke="#8c7f60" stroke-width="1.6"/><path d="M12 28V15M36 28V15" stroke="#8f6b3e" stroke-width="3"/>` +
    `<path d="M5 17L24 4L43 17Z" fill="#a8743f"/><path d="M24 17V23" stroke-width="1.6"/>` +
    `<path d="M21 23H27V27H21Z" fill="#8f6b3e" stroke-width="1.6"/>`),
  "piece:pavilion": svg(`<path d="M4 20L24 5L44 20Z" fill="#5f98a4"/><path d="M12 14.5L20 20M24 5V20M36 14.5L28 20" ` +
    `stroke="#386470" stroke-width="1.6"/><path d="M7 20H41V24H7Z" fill="#c4b693"/>` +
    `<path d="M9 24H14V43H9ZM21.5 24H26.5V43H21.5ZM34 24H39V43H34Z" fill="#d6c9a8"/>`),
  "piece:tree": svg(`<path d="M20 45L21 27H27L28 45L32 46H16Z" fill="#8f6b3e"/><path d="M12 30C5 30 4 21 10 19C9 11 17 ` +
    `7 21 9C25 3 35 6 35 13C43 14 43 26 36 28C32 33 17 33 12 30Z" fill="#6aa648"/>` +
    `<path d="M15 21C17 18 20 18 22 20M27 15C29 13 32 14 33 16M26 25C28 23 31 23 33 25" stroke="#3f7030" ` +
    `stroke-width="1.8"/>`),
  "piece:boulder": svg(`<path d="M5 38L9 21L19 11L32 12L42 23L44 37L36 43H12Z" fill="#b3a584"/>` +
    `<path d="M19 11L22 22L9 21M22 22L34 26L42 23M34 26L36 43M22 22L18 34L5 38M18 34L36 43" stroke="#8c7f60" ` +
    `stroke-width="1.6"/>`),
  "piece:crystals": svg(`<path d="M18 43V14L24 4L30 14V43Z" fill="#9fb0f4"/><path d="M8 43L6 28L11 21L17 27L18 43Z" ` +
    `fill="#7d8fe0"/><path d="M30 43L32 24L38 18L42 26L39 43Z" fill="#7d8fe0"/><path d="M24 4V43M11 21L13 43M38 18L35 43" ` +
    `stroke="#e4eaff" stroke-width="1.6"/>`),
  "piece:mushroom": svg(`<path d="M19 26H29L31 44H17Z" fill="#e8dcc0"/><path d="M4 26C5 12 15 5 24 5C33 5 43 12 44 26C38 ` +
    `30 10 30 4 26Z" fill="#cc5040"/><path d="M14 17A3 3 0 1 0 14.1 17ZM26 10A3 3 0 1 0 26.1 10ZM34 19A3 3 0 1 0 34.1 19Z" ` +
    `fill="#f4e4c8" stroke-width="1.4"/>`),
  "piece:fence": svg(`<path d="M4 20H44V25H4ZM4 32H44V37H4Z" fill="#b98850"/><path d="M8 44V15L11 11L14 15V44ZM21 44V15` +
    `L24 11L27 15V44ZM34 44V15L37 11L40 15V44Z" fill="#d0a066"/>`),
  "piece:lamp": svg(`<path d="M22.5 20H25.5V40H22.5Z" fill="#6f6c78"/><path d="M17 45L19 40H29L31 45Z" fill="#6f6c78"/>` +
    `<path d="M18 9H30L28 20H20Z" fill="#ffe28c"/><path d="M15 9L24 3L33 9Z" fill="#6f6c78"/>` +
    `<path d="M9 13H12M36 13H39M12 5L14 7M36 5L34 7" stroke="#f2c14e" stroke-width="2"/>`),
  "piece:table": svg(`<path d="M4 19L12 13H40L44 19Z" fill="#c99a5f"/><path d="M4 19H44V24H4Z" fill="#a8743f"/>` +
    `<path d="M7 24H11V42H7ZM37 24H41V42H37ZM14 24H17V36H14ZM31 24H34V36H31Z" fill="#8f6b3e"/>`),
  "piece:bookcase": svg(`<path d="M6 4H42V44H6Z" fill="#8f6b3e"/><path d="M10 8H38V20H10ZM10 24H38V38H10Z" ` +
    `fill="#4a3320" stroke-width="1.6"/><path d="M12 20V10H16V20ZM16 20V12H20V20ZM28 20V11H32V20Z" fill="#c4483c" ` +
    `stroke-width="1.4"/><path d="M20 20V10H24V20ZM13 38V27H17V38ZM25 38V28H29V38Z" fill="#4f8f7a" stroke-width="1.4"/>` +
    `<path d="M17 38V26H21V38ZM29 38V26H33V38ZM32 20V10H36V20Z" fill="#d8ae4c" stroke-width="1.4"/>`),

  // ------------------------------------------------------------------------------------------------- the things
  chest: svg(`<path d="M6 22H42V41H6Z" fill="#b8743a"/><path d="M6 22V17C6 11 10 8 16 8H32C38 8 42 11 42 17V22Z" ` +
    `fill="#d08a48"/><path d="M12 8.5V41M36 8.5V41" stroke="#f2c14e" stroke-width="4"/>` +
    `<path d="M12 8.5V41M36 8.5V41" stroke-width="1" opacity="0.5"/><path d="M20 18H28V28H20Z" fill="#f2c14e"/>` +
    `<path d="M24 22V25" stroke-width="2"/>`),
  pot: svg(`<path d="M16 12C11 15 6 21 7 29C8 37 15 42 24 42C33 42 40 37 41 29C42 21 37 15 32 12Z" fill="#dd8a52"/>` +
    `<path d="M14 6H34V12H14Z" fill="#c4703c"/><path d="M18 9H30" stroke="#3b2418" stroke-width="3"/>` +
    `<path d="M9 25C18 29 30 29 39 25" stroke="#f6c08f" stroke-width="2.4"/>`),
  crate: svg(`<path d="M6 6H42V42H6Z" fill="#cf9f5c"/><path d="M12 12H36V36H12Z" fill="#b8874a"/>` +
    `<path d="M12 32L32 12H36V16L16 36H12Z" fill="#e3b978"/>`),
  sign: svg(`<path d="M21 27H27V44H21Z" fill="#8a5a2b"/><path d="M6 7H42V28H6Z" fill="#d09356"/>` +
    `<path d="M12 14H36M12 21H29" stroke="#5b3a1a" stroke-width="2.4"/>`),
  torch: svg(`<path d="M20 44L21.5 28H26.5L28 44Z" fill="#7a8291"/><path d="M12 23H36L32 30H16Z" fill="#545c6b"/>` +
    `<path d="M24 3C30 10 34 14 32 19.5C30.8 22.5 27.5 24 24 24C19.5 24 16 21 16.5 17C17 13.5 20 12 21 8C23 11 24 12.5 ` +
    `25.5 13.5C26 10 25.5 6.5 24 3Z" fill="#ff9b2e"/>` +
    `<path d="M24 12C27 16 28 18 27 20.5C26 22 22 22 21.2 20.3C20.3 18.2 22 16 24 12Z" fill="#ffe14d" stroke="none"/>`),
  block: svg(`<path d="M6 16L14 8H42L34 16Z" fill="#c6cddb"/><path d="M34 16L42 8V34L34 42Z" fill="#7d8698"/>` +
    `<path d="M6 16H34V42H6Z" fill="#a2abbd"/><path d="M11 29H27M22 23.5L27.5 29L22 34.5" stroke-width="2.8"/>`),
  switch: svg(`<path d="M3 31L24 21L45 31L24 41Z" fill="#9aa1ad"/><path d="M3 31V35L24 45L45 35V31L24 41Z" ` +
    `fill="#6f7682"/><path d="M14 23V28C14 30.8 18.5 33 24 33C29.5 33 34 30.8 34 28V23" fill="#b83a3a"/>` +
    `<ellipse cx="24" cy="23" rx="10" ry="5" fill="#f06262"/>`),
  pickup: svg(`<path d="M24 41C11 32 5 25 5 17.5C5 11.5 9.5 7.5 15 7.5C19 7.5 22 9.5 24 13C26 9.5 29 7.5 33 7.5C38.5 ` +
    `7.5 43 11.5 43 17.5C43 25 37 32 24 41Z" fill="#f2557a"/><path d="M11 17C11 14 13 12.5 15.5 12.5" ` +
    `stroke="#ffd6e1" stroke-width="2.6"/>`),
  // the crystal (the general thing): a golden gem, glowing
  thing: svg(`<ellipse cx="24" cy="44" rx="8" ry="2.2" fill="#1d2433" fill-opacity=".22" stroke="none"/>` +
    `<path d="M24 4L36 18L24 40L12 18Z" fill="#ffd23f" stroke="none"/><path d="M24 4L19 18H12Z" fill="#fff3b0" ` +
    `stroke="none"/><path d="M29 18H36L24 40Z" fill="#e8a617" stroke="none"/>` +
    `<path d="M12 18H36M19 18L24 4L29 18M19 18L24 40L29 18" stroke-width="1.5"/><path d="M24 4L36 18L24 40L12 18Z"/>` +
    `<path d="M40 5L41.4 8.6L45 10L41.4 11.4L40 15L38.6 11.4L35 10L38.6 8.6Z" fill="#ffffff" stroke-width="1.5"/>` +
    `<path d="M8 29L9 31.8L11.8 32.8L9 33.8L8 36.6L7 33.8L4.2 32.8L7 31.8Z" fill="#ffffff" stroke-width="1.3"/>`),

  // ------------------------------------------------------------------------------------------------- the enemies
  "enemy:keese": svg(`<path d="M18 23C14 15 8 13 2 15C5 18.5 5 22 4 26C7.5 24 11 25 12 28C14 26 17 27 18.5 30Z" ` +
    `fill="#a184e6"/><path d="M30 23C34 15 40 13 46 15C43 18.5 43 22 44 26C40.5 24 37 25 36 28C34 26 31 27 29.5 ` +
    `30Z" fill="#a184e6"/><path d="M19.5 21L19 14L23 18.5M28.5 21L29 14L25 18.5" fill="#7b5cc4"/>` +
    `<ellipse cx="24" cy="26" rx="6.5" ry="8" fill="#7b5cc4"/><circle cx="21.6" cy="24.5" r="1.9" fill="#ffe14d" ` +
    `stroke="none"/><circle cx="26.4" cy="24.5" r="1.9" fill="#ffe14d" stroke="none"/>` +
    `<path d="M22 30.5L23 32.5L24 30.8L25 32.5L26 30.5" stroke="#ffffff" stroke-width="1.4"/>`),
  "enemy:chuchu": svg(`<path d="M24 7C31 7 34 15 37 23C40 30 43 35 40 39.5C37 43.5 11 43.5 8 39.5C5 35 8 30 11 23C14 ` +
    `15 17 7 24 7Z" fill="#59c977"/><path d="M16.5 20C17.5 16 19.5 13.5 22 12.5" stroke="#d2f7dc" stroke-width="3"/>` +
    `<ellipse cx="19" cy="29" rx="2.2" ry="3.2" fill="${INK}" stroke="none"/>` +
    `<ellipse cx="29" cy="29" rx="2.2" ry="3.2" fill="${INK}" stroke="none"/>`),
  "enemy:deku_baba": svg(`<path d="M24 31C27 36 21 40 24 46" stroke-width="7"/><path d="M24 31C27 36 21 40 24 46" ` +
    `stroke="#4f9e33" stroke-width="3.2"/><path d="M23 43C17 37 9 38 5 45C12 46.5 18 46.5 23 43Z" fill="#6cc04a"/>` +
    `<path d="M25 43C31 37 39 38 43 45C36 46.5 30 46.5 25 43Z" fill="#6cc04a"/>` +
    `<path d="M7 17H41L38.5 22H10.5Z" fill="#c2304a"/><path d="M7 17C8 9 15 4 24 4C33 4 40 9 41 17Z" fill="#6cc04a"/>` +
    `<path d="M10.5 22C12.5 28 18 31.5 24.5 31.5C31 31.5 36.5 28 38.5 22Z" fill="#5aa83b"/>` +
    `<path d="M12 17L14 20.5L16 17M19 17L21 20.5L23 17M26 17L28 20.5L30 17M33 17L35 20.5L37 17" fill="#ffffff" ` +
    `stroke-width="1.4"/>`),
  "enemy:mini_baba": svg(`<path d="M24 37C16 30 8 33 4 42C12 43.5 19 42 24 37Z" fill="#4f9e33"/>` +
    `<path d="M24 37C32 30 40 33 44 42C36 43.5 29 42 24 37Z" fill="#4f9e33"/>` +
    `<circle cx="24" cy="27" r="10" fill="#6cc04a"/><path d="M15.5 27C19 33 29 33 32.5 27Z" fill="#c2304a"/>` +
    `<path d="M18 27L19.5 29.5L21 27.2M27 27.2L28.5 29.5L30 27" fill="#ffffff" stroke-width="1.2"/>` +
    `<path d="M24 17C22 12 25 8 30 8C29 12.5 27.5 15 24 17Z" fill="#9ad97a"/>`),
  "enemy:skulltula": svg(`<path d="M24 2V13" stroke="#aab3c4" stroke-width="2"/>` +
    `<path d="M16 22L7 15L3 21M15 27L5 26L2 32M16 31L7 35L6 41M19 35L13 41L14 46M32 22L41 15L45 21M33 ` +
    `27L43 26L46 32M32 31L41 35L42 41M29 35L35 41L34 46" stroke-width="5"/>` +
    `<path d="M16 22L7 15L3 21M15 27L5 26L2 32M16 31L7 35L6 41M19 35L13 41L14 46M32 22L41 15L45 21M33 27L43 26L46 ` +
    `32M32 31L41 35L42 41M29 35L35 41L34 46" stroke="#c98a4b" stroke-width="2.2"/>` +
    `<circle cx="24" cy="29" r="10" fill="#b0773d"/>` +
    `<circle cx="24" cy="17.5" r="5.5" fill="#8a5a2b"/><circle cx="21.8" cy="17" r="1.6" fill="#ff5a4f" stroke="none"/>` +
    `<circle cx="26.2" cy="17" r="1.6" fill="#ff5a4f" stroke="none"/><path d="M19 28C21 31 27 31 29 28" ` +
    `stroke="#e2b07a" stroke-width="2.2"/>`),
  "enemy:guay": svg(`<path d="M33 27L46 22L43 29L46 34L34 32Z" fill="#59627a"/>` +
    `<path d="M7 26C9 20 15 18 21 20C28 22 33 24 37 29C35 35 27 38 19 36C13 35 8 31 7 26Z" fill="#6b778f"/>` +
    `<path d="M17 24C16 15 22 7 33 4C31 10 32 14 36 17C30 18 25 21 23 27Z" fill="#8a96ad"/>` +
    `<path d="M8 24.5L1.5 27L8.5 29Z" fill="#f2a33a"/><circle cx="12.5" cy="24" r="2" fill="#ffe14d" stroke="none"/>` +
    `<path d="M19 36L18 42M25 37L25 43" stroke-width="2.2"/>`),

  // ------------------------------------------------------------------------------------------------- the categories
  "cat:ground": svg(`<path d="M4 30L18 23L32 30L18 37Z" fill="#7fcf6b"/><path d="M4 30L18 37V43L4 36Z" fill="#a88d5a"/>` +
    `<path d="M18 37L32 30V36L18 43Z" fill="#bea270"/><path d="M18 18L32 11L46 18L32 25Z" fill="#7fcf6b"/>` +
    `<path d="M18 18L32 25V37L18 30Z" fill="#a88d5a"/><path d="M32 25L46 18V30L32 37Z" fill="#bea270"/>`),
  "cat:scenery": svg(`<path d="M8 38H30V44H8ZM8 5H30V11H8Z" fill="#b3a584"/><path d="M12 11H26V38H12Z" fill="#d6c9a8"/>` +
    `<path d="M17 14V35M21 14V35" stroke="#9c8f70" stroke-width="1.6"/><path d="M32 44C30 37 33 31 38 29C43 31 ` +
    `46 37 44 44Z" fill="#5fb85a"/>`),
  "cat:things": svg(`<path d="M18 5H44V31H18Z" fill="#cf9f5c"/><path d="M18 27L40 5H44V9L22 31H18Z" fill="#e3b978"/>` +
    `<path d="M11 20C7 23 4 27 5 33C6 39 11 43 18 43C25 43 30 39 31 33C32 27 29 23 25 20Z" fill="#dd8a52"/>` +
    `<path d="M10 15H26V20H10Z" fill="#c4703c"/><path d="M7 30C13 33 23 33 29 30" stroke="#f6c08f" stroke-width="2.2"/>`),
  "cat:enemies": svg(`<path d="M24 6C32 6 36 14 39 22C42 30 45 35 41.5 39.5C38 44 10 44 6.5 39.5C3 35 6 30 9 22C12 14 ` +
    `16 6 24 6Z" fill="#f0664f"/><path d="M14 22L21 25.5M34 22L27 25.5" stroke-width="2.8"/>` +
    `<circle cx="18.5" cy="29" r="2.6" fill="${INK}" stroke="none"/><circle cx="29.5" cy="29" r="2.6" fill="${INK}" ` +
    `stroke="none"/><path d="M19 36.5Q24 33.5 29 36.5" stroke-width="2.4"/>`),
  "cat:puzzles": svg(`<path d="M8 14H18C17 8 21 5 24 5C27 5 31 8 30 14H40V24C34 23 31 27 31 30C31 33 34 37 40 36V44H8V35` +
    `C14 36 17 33 17 30C17 27 14 23 8 24Z" fill="#3fb6ad"/>`),
  "cat:doors": svg(`<path d="M9 44V18C9 9 16 4 24 4C32 4 39 9 39 18V44Z" fill="#b8743a"/>` +
    `<path d="M24 5V44M16.5 7.5V44M31.5 7.5V44" stroke="#7d4a1f" stroke-width="1.8"/>` +
    `<circle cx="30" cy="27" r="2.4" fill="#f2c14e"/><path d="M5 44H43"/>`),
  "cat:people": svg(`<path d="M8 44C8 34 15 28 24 28C33 28 40 34 40 44Z" fill="#4f8fe6"/>` +
    `<circle cx="24" cy="16" r="9" fill="#f3c9a0"/><path d="M15 15C15 9 19 6 24 6C29 6 33 9 33 15C30 12 27 11 24 11` +
    `C21 11 18 12 15 15Z" fill="#6b4a2b"/>`),
  "cat:boss": svg(`<path d="M12 17C8 13 7 7 9 3C12 7 15 9 18 10M36 17C40 13 41 7 39 3C36 7 33 9 30 10" ` +
    `fill="#f3ead8"/><path d="M24 9C35 9 42 17 42 27C42 37 34 44 24 44C14 44 6 37 6 27C6 17 13 9 24 9Z" ` +
    `fill="#d8433f"/><path d="M13 22L21 26M35 22L27 26" stroke-width="3"/><path d="M16 27L21 28.5L16 31ZM32 27L27 ` +
    `28.5L32 31Z" fill="#ffe14d" stroke-width="1.6"/><path d="M15 36H33L30 40L27 37L24 40L21 37L18 40Z" ` +
    `fill="#ffffff" stroke-width="1.8"/>`),
  "cat:items": svg(`<path d="M14 6H34L44 18L24 43L4 18Z" fill="#5fd3e8"/><path d="M4 18H44M14 6L19 18L24 43L29 18L34 6" ` +
    `stroke-width="1.8"/><path d="M19 18L24 6L29 18" stroke-width="1.8"/><path d="M10 15L14 10" stroke="#e6fbff" ` +
    `stroke-width="2.4"/>`),
};

for (const [name, body] of Object.entries(ART)) registerArt(name, body);

export const MAKE_ART = Object.keys(ART);
