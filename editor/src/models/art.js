// The models part's pictures (EASY.md, "Shared pieces"): each kind of model (group:<key>, also what stands for a model
// until it's drawn from the maker's ROM), the palette's category, and the bubble's choices for a model: the motions a
// crystal hasn't (motion:<name>), what walking into it does (solid:<what>) and hitting it (hit:<what>). The editor's own
// drawings on a 48 by 48 grid, as the others'.
import { registerArt } from "../ui/art.js";

const INK = "#1d2433";
const svg = (body) => `<svg viewBox="0 0 48 48" xmlns="http://www.w3.org/2000/svg" fill="none" stroke="${INK}" ` +
  `stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round">${body}</svg>`;
const BLUE = "#2f7de1";
const crate = (x, y, s = 1) => `<g transform="translate(${x} ${y}) scale(${s})"><path d="M0 -12L12 -6V7L0 13L-12 7V-6Z" ` +
  `fill="#c98a4b"/><path d="M0 -12L12 -6L0 0L-12 -6Z" fill="#e6b27a"/><path d="M0 0V13"/></g>`;
const tip = (x, y, deg) => `<path d="M0 -5L6 0L0 5Z" transform="translate(${x} ${y}) rotate(${deg})" fill="${BLUE}" ` +
  `stroke-width="1.8"/>`;
const way = (d) => `<path d="${d}" stroke-width="7"/><path d="${d}" stroke="${BLUE}" stroke-width="3"/>`;

const ART = {
  "cat:models": `<path d="M5 40V15L14 9L23 15V40Z" fill="#7b5cc4"/><path d="M10 40V28H18V40Z" fill="#ffd34d"/>` +
    `<circle cx="33" cy="15" r="6" fill="#ffd08a"/><path d="M23 41C23 30 27 24 33 24C39 24 43 30 43 41Z" fill="#4fb4ff"/>` +
    `<path d="M3 41H45"/>`,
  "group:people": `<circle cx="17" cy="15" r="7" fill="#ffd08a"/><path d="M5 41C5 30 10 25 17 25C24 25 29 30 29 41Z" ` +
    `fill="#4fb4ff"/><circle cx="34" cy="20" r="5.5" fill="#ffd08a"/><path d="M29 41C29 33 30 28.5 34 28.5C40 28.5 43 33 ` +
    `43 41Z" fill="#59c977"/>`,
  "group:link": `<path d="M12 21C12 9 24 5 42 12C34 13 33 17 35 22Z" fill="#59c977"/><circle cx="23" cy="25" r="10" ` +
    `fill="#ffd08a"/><path d="M12 21C18 17 28 17 35 22"/><path d="M8 43C9 36 15 35 23 35C31 35 37 36 38 43Z" fill="#59c977"/>`,
  "group:enemies": `<path d="M9 20L6 7L16 13C21 10 27 10 32 13L42 7L39 20C43 32 36 42 24 42C12 42 5 32 9 20Z" ` +
    `fill="#e36a5c"/><path d="M14 22L21 25M34 22L27 25"/><circle cx="18" cy="28" r="2.3" fill="${INK}"/><circle cx="30" ` +
    `cy="28" r="2.3" fill="${INK}"/><path d="M16 35L20 33L24 36L28 33L32 35" fill="#ffffff"/>`,
  "group:bosses": `<path d="M8 34L5 13L15 21L24 8L33 21L43 13L40 34Z" fill="#ffd34d"/><path d="M8 34H40V41H8Z" ` +
    `fill="#e8a617"/><circle cx="24" cy="27" r="3.5" fill="#e36a5c"/>`,
  "group:animals": `<ellipse cx="24" cy="31" rx="10" ry="8.5" fill="#c98a4b"/><ellipse cx="10" cy="21" rx="4" ry="5.5" ` +
    `fill="#c98a4b"/><ellipse cx="19" cy="12" rx="4" ry="5.5" fill="#c98a4b"/><ellipse cx="30" cy="12" rx="4" ry="5.5" ` +
    `fill="#c98a4b"/><ellipse cx="38" cy="21" rx="4" ry="5.5" fill="#c98a4b"/>`,
  "group:items": `<path d="M19 6H29V14L36 21V40C36 42 35 43 33 43H15C13 43 12 42 12 40V21L19 14Z" fill="#e4f3ff"/>` +
    `<path d="M12 27H36V40C36 42 35 43 33 43H15C13 43 12 42 12 40Z" fill="#e36a5c"/><path d="M17 6H31" stroke-width="4"/>`,
  "group:masks": `<path d="M8 10C18 6 30 6 40 10C41 26 36 40 24 44C12 40 7 26 8 10Z" fill="#f2c14e"/><path d="M14 20C17 17 ` +
    `20 18 21 21C18 23 15 23 14 20ZM34 20C31 17 28 18 27 21C30 23 33 23 34 20Z" fill="${INK}"/><path d="M18 33C22 36 26 36 ` +
    `30 33"/>`,
  "group:props": `<path d="M13 5V26H35V5Z" fill="#c98a4b"/><path d="M9 26H39V32H9Z" fill="#e6b27a"/><path d="M12 32V44M36 ` +
    `32V44" stroke-width="4"/><path d="M20 10V21M28 10V21" stroke-width="2"/>`,
  "group:plants": `<path d="M21 28H27V44H21Z" fill="#a0703c"/><path d="M24 4C33 4 37 11 36 16C42 19 41 30 33 31H15C7 30 6 19 ` +
    `12 16C11 11 15 4 24 4Z" fill="#59b04a"/><path d="M17 16C18 12 21 10 24 10" stroke="#c8f0b4"/>`,
  "group:doors": `<path d="M10 44V17A14 14 0 0 1 38 17V44Z" fill="#a0703c"/><path d="M19 7V44M29 7V44" stroke-width="1.8"/>` +
    `<circle cx="33" cy="28" r="2.2" fill="#ffd34d"/><path d="M6 44H42"/>`,
  "group:machines": `<path d="M21 4H27L28 10L33 12L38 9L42 14L38 19L40 24L45 26V31L39 32H9L3 31V26L8 24L10 19L6 14L10 9L15 ` +
    `12L20 10Z" fill="#a8b4c4"/><circle cx="24" cy="23" r="6" fill="#e4e7ec"/><path d="M6 37H42V43H6Z" fill="#7f8cff"/>`,
  "group:buildings": `<path d="M9 44V21L24 6L39 21V44Z" fill="#e6d3a8"/><path d="M4 23L24 4L44 23L39 26L24 12L9 26Z" ` +
    `fill="#e36a5c"/><path d="M20 44V31H28V44Z" fill="#a0703c"/>`,
  "group:effects": `<path d="M24 4L28 19L43 24L28 29L24 44L20 29L5 24L20 19Z" fill="#fff0a8"/><path d="M38 5L39.5 10L44 ` +
    `11.5L39.5 13L38 18L36.5 13L32 11.5L36.5 10Z" fill="#7fe3ff" stroke-width="1.6"/>`,
  "motion:float": `${crate(20, 21)}<path d="M9 42C14 38 18 38 22 42C26 46 30 46 35 42" stroke="${BLUE}" stroke-width="3"/>` +
    `${way("M40 14V30")}${tip(40, 11, -90)}`,
  "motion:slide": `${crate(24, 19)}${way("M10 40H38")}${tip(38, 40, 0)}${tip(10, 40, 180)}`,
  "motion:lift": `${crate(18, 32, 0.95)}${way("M39 12V40")}${tip(39, 10, -90)}<path d="M8 13L18 8L28 13" ` +
    `stroke-dasharray="3 4" stroke-width="2"/>`,
  "motion:rock": `<g transform="rotate(-16 24 40)">${crate(24, 25)}</g>${way("M10 16C16 7 32 7 38 16")}${tip(38, 17, 60)}` +
    `${tip(10, 17, 120)}`,
  "motion:face": `<path d="M4 24C12 11 36 11 44 24C36 37 12 37 4 24Z" fill="#ffffff"/><circle cx="28" cy="24" r="8" ` +
    `fill="#59c977"/><circle cx="30" cy="24" r="3.4" fill="${INK}"/>`,
  "solid:none": `<g opacity="0.5" stroke-dasharray="4 4">${crate(28, 24)}</g>${way("M5 30H36")}${tip(36, 30, 0)}`,
  "solid:round": `${crate(32, 24)}${way("M4 30H13")}${tip(12, 30, 0)}<path d="M18 16V42" stroke="#e36a5c" ` +
    `stroke-width="4"/>`,
  "solid:box": `${crate(24, 34)}<circle cx="24" cy="6" r="4" fill="#ffd08a"/><path d="M18 21C18 14 20 12 24 12C28 12 30 14 ` +
    `30 21Z" fill="#59c977"/>`,
  "hit:break": `<path d="M8 40L6 24L18 14L21 24L17 30L24 42Z" fill="#c98a4b"/><path d="M40 40L42 24L31 14L27 24L32 30L27 ` +
    `42Z" fill="#e6b27a"/><path d="M24 3V9M14 5L17 10M34 5L31 10" stroke="#e36a5c" stroke-width="3"/>`,
};
for (const [name, body] of Object.entries(ART)) registerArt(name, svg(body));
