// The connect lane's pictures (EASY.md, "Shared pieces": src/ui/art.js): the doors' kinds (door:<kind>), the locks
// (lock:<what>), the start point (start), a connection's two ends (wire:cause, wire:effect) and its knob (wire:link),
// a rule (rule), the items a chest, a pot or a pickup holds (item:<name>), the bubbles' little choices (a chest's size,
// a torch lit or not, a switch's kind, a block's size) and the map's (a dungeon's kind, its music). All the editor's own
// drawings on a 48 by 48 grid: bold shapes with a dark outline, in colours that read on light and dark panels.
import { hasArt, registerArt } from "../ui/art.js";

const O = "#1f2430";
const svg = (body) => `<svg viewBox="0 0 48 48" xmlns="http://www.w3.org/2000/svg" stroke-linejoin="round" ` +
  `stroke-linecap="round">${body}</svg>`;
const st = (w = 3) => `stroke="${O}" stroke-width="${w}"`;
// A bold line: the outline under it, its colour over it
const bar = (d, fill, w = 4) => `<path d="${d}" fill="none" stroke="${O}" stroke-width="${w + 5}"/>` +
  `<path d="${d}" fill="none" stroke="${fill}" stroke-width="${w}"/>`;

// The pictures, kept as strings too: the map draws them in its SVG (artSvg)
const ART = {};
function add(name, body) {
  ART[name] = svg(body);
}
export const artSvg = (name) => ART[name] || null;
export const artUrl = (name) => (ART[name] ? "data:image/svg+xml;charset=utf-8," + encodeURIComponent(ART[name]) : null);

// ------------------------------------------------------------------------------------------------- items
const rupee = (fill, shine, big = false) => (big ?
  `<path d="M24 2 39 13v22L24 46 9 35V13z" fill="${fill}" ${st()}/><path d="M24 10 32 16v16l-8 6-8-6V16z" ` +
  `fill="${shine}" opacity=".6"/>` :
  `<path d="M24 5 35 14v20L24 43 13 34V14z" fill="${fill}" ${st()}/><path d="M24 12 30 17v14l-6 5-6-5V17z" ` +
  `fill="${shine}" opacity=".6"/>`);
add("item:rupee_green", rupee("#2fb75a", "#bff5cf"));
add("item:rupee_blue", rupee("#2f7de1", "#c4dcff"));
add("item:rupee_red", rupee("#e0383e", "#ffd0d0"));
add("item:rupee_purple", rupee("#9b4fd8", "#ead4ff"));
add("item:rupee_silver", rupee("#b9c2cf", "#ffffff"));
add("item:rupee_huge", rupee("#e8b928", "#fff3c2", true));
add("item:rupee_10", rupee("#2fb75a", "#bff5cf") + `<circle cx="36" cy="36" r="8" fill="#fff" ${st(2.5)}/>` +
  `<path d="M33 33v6M37 33a2 3 0 1 1 0 .1" stroke="${O}" stroke-width="2" fill="none"/>`);
const HEART = "M24 41C10 31 5 24 5 16.5 5 10.5 9.5 6 15 6c4 0 7 2.2 9 5.5C26 8.2 29 6 33 6c5.5 0 10 4.5 10 10.5C43 24 " +
  "38 31 24 41z";
add("item:heart", `<path d="${HEART}" fill="#e8394a" ${st()}/><path d="M12 13c1.5-2.5 4-3 6-2" stroke="#fff" ` +
  `stroke-width="3" fill="none" opacity=".75"/>`);
add("item:hearts_3", `<g transform="translate(-4 4) scale(.62)"><path d="${HEART}" fill="#e8394a" ${st(4)}/></g>` +
  `<g transform="translate(18 4) scale(.62)"><path d="${HEART}" fill="#e8394a" ${st(4)}/></g>` +
  `<g transform="translate(7 18) scale(.62)"><path d="${HEART}" fill="#e8394a" ${st(4)}/></g>`);
add("item:heart_piece", `<path d="${HEART}" fill="#f8d5d9" ${st()}/><path d="M24 11.5C22 8.2 19 6 15 6 9.5 6 5 10.5 5 ` +
  `16.5c0 2.7.7 5.3 2.2 8H24z" fill="#e8394a" ${st()}/>`);
add("item:heart_container", `<path d="${HEART}" fill="#e8394a" stroke="#f2c14e" stroke-width="7"/><path d="${HEART}" ` +
  `fill="none" ${st(2)}/><path d="M13 14c1.5-2.5 4-3 6-2" stroke="#fff" stroke-width="3" fill="none" opacity=".75"/>`);
const key = (fill, bow = 9) => `<circle cx="16" cy="16" r="${bow}" fill="${fill}" ${st()}/><circle cx="16" cy="16" ` +
  `r="3.5" fill="${O}"/>` + bar("M22 22 40 40", fill, 4.5) + bar("M33 33 29 37", fill, 4) + bar("M38 38 34 42", fill, 4);
add("item:small_key", key("#c9d0da"));
add("item:boss_key", key("#e85a4f", 11) + `<path d="M16 9l4 7-4 7-4-7z" fill="#f2c14e" ${st(1.5)}/>`);
add("item:map", `<path d="M6 10l12-4 12 4 12-4v32l-12 4-12-4-12 4z" fill="#f0dca8" ${st()}/><path d="M18 6v32M30 10v32" ` +
  `stroke="${O}" stroke-width="2"/><path d="M10 26l5-4 6 5 6-6 6 5 6-4" stroke="#d0473b" stroke-width="2.5" ` +
  `fill="none" stroke-dasharray="3 3"/>`);
add("item:compass", `<circle cx="24" cy="24" r="18" fill="#f0dca8" ${st()}/><path d="M24 9l5 15-5 15-5-15z" ` +
  `fill="#e0383e" ${st(2)}/><path d="M24 24l5 0-5 15-5-15z" fill="#c9d0da"/><circle cx="24" cy="24" r="2.5" fill="${O}"/>`);
const arrow = (head) => bar("M9 39 36 12", "#c08a4b", 3.5) + `<path d="M31 9l11-3-3 11z" fill="${head}" ${st(2.5)}/>` +
  `<path d="M9 39l-3-8 8 3M13 35l-3-8 8 3" fill="#f2f2f2" ${st(2)}/>`;
add("item:arrows", arrow("#c9d0da") + `<g transform="translate(9 0)" opacity=".9">` + bar("M6 30 22 14", "#c08a4b", 3) +
  `</g>`);
add("item:arrow_fire", arrow("#ff7a2e") + `<circle cx="38" cy="10" r="6" fill="#ffb347" opacity=".55"/>`);
add("item:arrow_ice", arrow("#7fd6ff") + `<circle cx="38" cy="10" r="6" fill="#bfefff" opacity=".6"/>`);
add("item:arrow_light", arrow("#fff3a6") + `<circle cx="38" cy="10" r="7" fill="#fff6c8" opacity=".7"/>`);
const bomb = `<circle cx="22" cy="28" r="15" fill="#3a4a8c" ${st()}/><rect x="17" y="9" width="10" height="6" rx="2" ` +
  `fill="#9aa3b5" ${st(2.5)}/><path d="M27 10c4-6 9-6 12-3" stroke="${O}" stroke-width="3" fill="none"/>` +
  `<circle cx="16" cy="22" r="3.5" fill="#8fa6ff" opacity=".8"/>`;
add("item:bombs", bomb + `<path d="M40 4l1.5 3.5L45 9l-3.5 1.5L40 14l-1.5-3.5L35 9l3.5-1.5z" fill="#ffd34d" ${st(1.5)}/>`);
add("item:bombchus", `<circle cx="22" cy="26" r="14" fill="#6b4b8c" ${st()}/><path d="M36 26c5 0 7 4 7 8" ` +
  `stroke="${O}" stroke-width="3" fill="none"/><circle cx="14" cy="40" r="4" fill="#c9d0da" ${st(2)}/><circle cx="30" ` +
  `cy="40" r="4" fill="#c9d0da" ${st(2)}/><circle cx="16" cy="22" r="3" fill="#fff"/><circle cx="16" cy="22" r="1.5" ` +
  `fill="${O}"/>`);
add("item:deku_nuts", `<path d="M24 8c9 0 15 8 15 17s-6 16-15 16S9 34 9 25 15 8 24 8z" fill="#a8763a" ${st()}/><path ` +
  `d="M12 20c6-3 18-3 24 0" stroke="${O}" stroke-width="2.5" fill="none"/><path d="M24 8c-2-3 0-5 2-5" stroke="${O}" ` +
  `stroke-width="3" fill="none"/>`);
add("item:deku_stick", bar("M10 40 38 8", "#b88a52", 5) + `<path d="M34 12l6-6" stroke="#6d4b22" stroke-width="3"/>`);
const jar = (fill, s) => `<g transform="translate(${24 - 24 * s} ${26 - 24 * s}) scale(${s})"><path d="M17 8h14v6l5 6v18a6 ` +
  `6 0 0 1-6 6H18a6 6 0 0 1-6-6V20l5-6z" fill="${fill}" ${st(3 / s)}/><rect x="15" y="4" width="18" height="6" rx="2" ` +
  `fill="#c08a4b" ${st(2.5 / s)}/></g>`;
add("item:magic_small", jar("#3fc46e", 0.72));
add("item:magic_big", jar("#3fc46e", 0.98));
add("item:fairy", `<ellipse cx="13" cy="20" rx="9" ry="12" fill="#d6f2ff" ${st(2.5)} transform="rotate(-25 13 20)"/>` +
  `<ellipse cx="35" cy="20" rx="9" ry="12" fill="#d6f2ff" ${st(2.5)} transform="rotate(25 35 20)"/><circle cx="24" ` +
  `cy="28" r="9" fill="#ff8fc8" ${st()}/><circle cx="21" cy="25" r="3" fill="#fff" opacity=".8"/>`);
add("item:magic_beans", `<ellipse cx="17" cy="26" rx="8" ry="12" fill="#8a5a2e" ${st()} transform="rotate(-20 17 26)"/>` +
  `<ellipse cx="31" cy="24" rx="8" ry="12" fill="#a8763a" ${st()} transform="rotate(20 31 24)"/>`);
add("item:powder_keg", `<path d="M12 10h24l3 14-3 14H12L9 24z" fill="#b5763a" ${st()}/><path d="M10 17h28M10 31h28" ` +
  `stroke="${O}" stroke-width="2.5"/><path d="M24 10c0-4 3-6 6-5" stroke="${O}" stroke-width="3" fill="none"/>`);
add("item:sword", bar("M12 36 38 10", "#d9e0ea", 5) + bar("M9 27l12 12", "#c08a4b", 4) + bar("M7 41 13 35", "#6d4b22", 4));
add("item:shield", `<path d="M24 5l16 6v12c0 10-7 17-16 21C15 40 8 33 8 23V11z" fill="#2f6fd0" ${st()}/><path d="M24 12l9 ` +
  `4v8c0 6-4 10-9 13-5-3-9-7-9-13v-8z" fill="#e0383e" ${st(2)}/>`);
const bottle = (fill) => `<path d="M19 5h10v9c6 3 9 8 9 14v9a7 7 0 0 1-7 7H17a7 7 0 0 1-7-7v-9c0-6 3-11 9-14z" ` +
  `fill="#e6f3ff" ${st()}/>` + (fill ? `<path d="M12.5 26h23v11a5 5 0 0 1-5 5h-13a5 5 0 0 1-5-5z" fill="${fill}"/>` : "") +
  `<rect x="17" y="2" width="14" height="6" rx="2" fill="#c08a4b" ${st(2.5)}/><path d="M16 22c1-3 3-5 5-6" ` +
  `stroke="#fff" stroke-width="2.5" fill="none"/>`;
add("item:bottle", bottle(null));
add("item:potion_red", bottle("#e0383e"));
add("item:potion_green", bottle("#3fc46e"));
add("item:potion_blue", bottle("#2f7de1"));
add("item:milk", bottle("#ffffff"));
add("item:chateau", bottle("#f2e2b8"));
add("item:mask", `<path d="M24 5c10 0 16 7 16 17 0 12-8 21-16 21S8 34 8 22C8 12 14 5 24 5z" fill="#f2d7a6" ${st()}/>` +
  `<path d="M14 20c2-3 6-3 8 0-2 3-6 3-8 0zM26 20c2-3 6-3 8 0-2 3-6 3-8 0z" fill="${O}"/><path d="M18 33c4 3 8 3 12 0" ` +
  `stroke="${O}" stroke-width="2.5" fill="none"/>`);
add("item:hookshot", bar("M8 40 26 22", "#9aa3b5", 5) + `<path d="M24 14l10-10 4 4-10 10M30 8l8 8" fill="#c9d0da" ` +
  `${st(2.5)}/><circle cx="10" cy="38" r="5" fill="#e0383e" ${st(2.5)}/>`);
add("item:lens", `<circle cx="20" cy="20" r="13" fill="#d6c4ff" ${st()}/><circle cx="20" cy="20" r="7" fill="#ffffff" ` +
  `opacity=".6"/>` + bar("M29 29 41 41", "#9b4fd8", 5));
add("item:quiver", `<path d="M14 12h16l4 30H18z" fill="#a8693a" ${st()}/>` + bar("M18 12 14 4", "#c08a4b", 2.5) +
  bar("M24 12V3", "#c08a4b", 2.5) + bar("M30 12l4-8", "#c08a4b", 2.5) + `<path d="M17 24h15" stroke="${O}" ` +
  `stroke-width="2.5"/>`);
add("item:bomb_bag", `<path d="M14 14h20l6 24a6 6 0 0 1-6 6H14a6 6 0 0 1-6-6z" fill="#a8763a" ${st()}/><path d="M14 14c2 ` +
  `-6 18-6 20 0" stroke="${O}" stroke-width="3" fill="none"/><circle cx="24" cy="31" r="7" fill="#3a4a8c" ${st(2.5)}/>`);
add("item:wallet", `<path d="M8 18c0-4 3-6 6-6h20c3 0 6 2 6 6v18c0 4-3 6-6 6H14c-3 0-6-2-6-6z" fill="#d0473b" ${st()}/>` +
  `<path d="M8 22h32" stroke="${O}" stroke-width="2.5"/><circle cx="24" cy="30" r="4" fill="#f2c14e" ${st(2)}/>`);
add("item:notebook", `<rect x="10" y="6" width="28" height="36" rx="3" fill="#3f7fd0" ${st()}/><path d="M16 6v36" ` +
  `stroke="${O}" stroke-width="2.5"/><path d="M21 16h11M21 23h11" stroke="#fff" stroke-width="2.5"/>`);
add("item:moons_tear", `<path d="M24 4c8 12 14 19 14 27a14 14 0 0 1-28 0c0-8 6-15 14-27z" fill="#6fb7ff" ${st()}/>` +
  `<path d="M18 30c0-4 2-7 4-9" stroke="#fff" stroke-width="3" fill="none"/>`);
add("item:pictograph", `<rect x="6" y="14" width="36" height="24" rx="4" fill="#7a8394" ${st()}/><circle cx="24" ` +
  `cy="26" r="8" fill="#2a3140" ${st(2.5)}/><circle cx="24" cy="26" r="3" fill="#8fa6ff"/><rect x="11" y="9" width="10" ` +
  `height="6" rx="2" fill="#9aa3b5" ${st(2)}/>`);
add("item:ice_trap", `<path d="M13 44 8 22l9-9 5-9 9 6 9 14-4 20z" fill="#a9e2f7" ${st()}/><path d="M17 13l5 12-8 8M22 25l12-3M22 ` +
  `25l5 15" stroke="#e9fbff" stroke-width="3" fill="none"/>`);
add("item:nothing", `<circle cx="24" cy="24" r="16" fill="none" stroke="#8a93a3" stroke-width="3.5" ` +
  `stroke-dasharray="6 5"/><path d="M17 31 31 17" stroke="#8a93a3" stroke-width="3.5"/>`);
add("item:item", `<rect x="9" y="9" width="30" height="30" rx="8" fill="#f2c14e" ${st()}/><path d="M24 15v18M15 24h18" ` +
  `stroke="${O}" stroke-width="4"/>`);

// ------------------------------------------------------------------------------------------------- doors and locks
const FRAME = "M6 44V19a18 18 0 0 1 36 0v25";
add("door:door", `<path d="${FRAME}z" fill="#8f98a6" ${st()}/><path d="M11 44V20a13 13 0 0 1 26 0v24z" fill="#b0703c" ` +
  `${st()}/><path d="M19 44V9.5M29 44V9.5" stroke="#7a4a26" stroke-width="2.5"/><circle cx="31.5" cy="30" r="2.8" ` +
  `fill="#f2c14e" ${st(1.5)}/>`);
add("door:bars", `<path d="${FRAME}z" fill="#8f98a6" ${st()}/><path d="M11 44V20a13 13 0 0 1 26 0v24z" fill="#232a36"/>` +
  bar("M17 11v33", "#c9d1dc", 3) + bar("M24 8v36", "#c9d1dc", 3) + bar("M31 11v33", "#c9d1dc", 3) +
  `<path d="M6 44h36" ${st(3)}/>`);
add("door:boss", `<path d="M4 44V18a20 20 0 0 1 40 0v26z" fill="#c4332b" ${st()}/><path d="M10 44V20a14 14 0 0 1 28 0v24z" ` +
  `fill="#4a2730" ${st()}/><path d="M24 6v38" stroke="#2c161c" stroke-width="2.5"/><rect x="17" y="24" width="14" ` +
  `height="11" rx="2" fill="#f2c14e" ${st(2.5)}/><path d="M19.5 24v-3a4.5 4.5 0 0 1 9 0v3" stroke="${O}" ` +
  `stroke-width="2.5" fill="none"/>`);
add("door:opening", `<path d="M4 44V19a20 20 0 0 1 40 0v25h-9V20a11 11 0 0 0-22 0v24z" fill="#8f98a6" ${st()}/>` +
  `<path d="M13 44V20a11 11 0 0 1 22 0v24z" fill="#cfe3c8" opacity=".55"/>`);
add("door:passage", `<path d="M4 44V19a20 20 0 0 1 40 0v25h-9V20a11 11 0 0 0-22 0v24z" fill="#8f98a6" ${st()}/>` +
  `<path d="M13 44V20a11 11 0 0 1 22 0v24z" fill="#0d1016"/><path d="M18 44V24a6 6 0 0 1 12 0v20" fill="#2a3140"/>`);
add("door:shutter", ART["door:bars"].replace(/^<svg[^>]*>|<\/svg>$/g, ""));
add("door:hall", ART["door:passage"].replace(/^<svg[^>]*>|<\/svg>$/g, ""));
const badge = (fill) => `<circle cx="24" cy="24" r="21" fill="${fill}" ${st()}/>`;
add("lock:key", badge("#fff3c4") + `<g transform="translate(5 5) scale(.8)">${key("#e8b928")}</g>`);
add("lock:boss-key", badge("#ffd9d4") + `<g transform="translate(5 5) scale(.8)">${key("#e85a4f", 11)}</g>`);
add("lock:switch", badge("#e4ecf7") + `<rect x="9" y="27" width="30" height="9" rx="3" fill="#7a8394" ${st(2.5)}/>` +
  `<path d="M14 27c0-5 5-8 10-8s10 3 10 8z" fill="#f2b632" ${st(2.5)}/>`);
add("lock:cleared", badge("#ddf3d6") + `<path d="M11 36c0-12 5-21 13-21s13 9 13 21z" fill="#6cc35a" ${st(2.5)}/>` +
  `<path d="M16 25l4 4M20 25l-4 4M28 25l4 4M32 25l-4 4" stroke="${O}" stroke-width="2.5"/>`);
add("lock:none", badge("#eef0f3") + `<path d="M15 25a9 9 0 0 1 18 0" stroke="${O}" stroke-width="3" fill="none"/>` +
  `<path d="M24 30v6" stroke="${O}" stroke-width="3"/>`);
add("start", `<path d="M12 5v39" stroke="${O}" stroke-width="6"/><path d="M12 5v39" stroke="#e4e7ec" stroke-width="2.5"/>` +
  `<path d="M13 6h25l-6 8.5 6 8.5H13z" fill="#36c46b" ${st()}/><ellipse cx="12" cy="44" rx="7" ry="2.5" fill="${O}" ` +
  `opacity=".35"/>`);
add("wire:cause", `<circle cx="24" cy="24" r="19" fill="#ffd34d" ${st()}/><path d="M27 8 14 27h9.5l-3 13 13-19.5H24z" ` +
  `fill="#fff8d6" ${st(2.5)}/>`);
add("wire:effect", `<circle cx="24" cy="24" r="19" fill="#ffffff" ${st()}/><circle cx="24" cy="24" r="12.5" ` +
  `fill="#ff6b61" ${st(2.5)}/><circle cx="24" cy="24" r="5.5" fill="#ffffff" ${st(2.5)}/>`);
add("wire:link", `<circle cx="24" cy="24" r="20" fill="#fff8d6" ${st()}/>` + bar("M15 29a5 5 0 0 1 0-7l4-4a5 5 0 0 1 7 0",
  "#e8b928", 3.5) + bar("M33 19a5 5 0 0 1 0 7l-4 4a5 5 0 0 1-7 0", "#e8b928", 3.5));
// What touching the crystal does, and how it moves (its bubble's choices): a small crystal, and its arrows
const gem = (x, y, k = 1) => `<g transform="translate(${x} ${y}) scale(${k})"><path d="M0 -15L11 -3L0 17L-11 -3Z" ` +
  `fill="#ffd23f"/><path d="M0 -15L-4.5 -3H-11Z" fill="#fff3b0"/><path d="M4.5 -3H11L0 17Z" fill="#e8a617"/>` +
  `<path d="M-11 -3H11M-4.5 -3L0 -15L4.5 -3M-4.5 -3L0 17L4.5 -3" fill="none" stroke="${O}" stroke-width="1.4"/>` +
  `<path d="M0 -15L11 -3L0 17L-11 -3Z" fill="none" ${st(2.6)}/></g>`;
const head = (x, y, deg) => `<path d="M0 -5L6 0L0 5Z" transform="translate(${x} ${y}) rotate(${deg})" fill="#2f7de1" ` +
  `${st(1.8)}/>`;
add("touch:hurt", `<path d="${HEART}" fill="#e8394a" ${st()}/><path d="M25 10L20 19L27 24L21 34" fill="none" ` +
  `stroke="${O}" stroke-width="4"/><path d="M25 10L20 19L27 24L21 34" fill="none" stroke="#fff" stroke-width="1.6"/>`);
add("motion:still", `<ellipse cx="24" cy="42" rx="10" ry="3" fill="${O}" fill-opacity=".25"/>${gem(24, 21)}`);
add("motion:spin", `<path d="M8 25A16 6 0 0 1 40 25" fill="none" stroke="#2f7de1" stroke-width="3.5" ` +
  `stroke-dasharray="4 4"/>${gem(24, 22, 0.9)}${bar("M40 25A16 6 0 0 1 12 29.5", "#2f7de1", 3)}${head(11, 29, 170)}`);
add("motion:bob", `${gem(19, 24, 0.85)}${bar("M38 13V35", "#2f7de1", 3)}${head(38, 9, -90)}${head(38, 39, 90)}`);
add("motion:circle", `<circle cx="24" cy="26" r="15" fill="none" stroke="#2f7de1" stroke-width="3.5" ` +
  `stroke-dasharray="5 4"/>${head(9, 26, 90)}${gem(35, 16, 0.6)}`);

// How long a rule waits: a clock, a little or most of it gone round
const clock = (arc) => `<circle cx="24" cy="26" r="17" fill="#ffffff" ${st()}/><path d="M24 26V9${arc}Z" ` +
  `fill="#ffd34d" stroke="${O}" stroke-width="2"/><circle cx="24" cy="26" r="17" fill="none" ${st()}/>` +
  `<path d="M20 4H28" ${st(3.5)}/>`;
add("wait:short", clock("A17 17 0 0 1 41 26"));
add("wait:long", clock("A17 17 0 1 1 7 26"));

add("rule", `<rect x="5" y="9" width="38" height="30" rx="6" fill="#b48cf2" ${st()}/><circle cx="15" cy="24" r="5" ` +
  `fill="#ffd34d" ${st(2.5)}/>` + bar("M22 24h9", "#ffffff", 3) + `<path d="M30 18l8 6-8 6z" fill="#ffffff" ${st(2.5)}/>`);
add("area", `<rect x="7" y="7" width="34" height="34" rx="5" fill="#b48cf2" fill-opacity=".35" stroke="${O}" ` +
  `stroke-width="3" stroke-dasharray="6 4"/><circle cx="24" cy="18" r="5" fill="#36c46b" ${st(2.5)}/><path d="M24 23v9` +
  `M18 27h12M24 32l-5 6M24 32l5 6" stroke="${O}" stroke-width="3" fill="none"/>`);

add("area:foes", `<rect x="7" y="7" width="34" height="34" rx="5" fill="#ff8a5c" fill-opacity=".3" stroke="${O}" ` +
  `stroke-width="3" stroke-dasharray="6 4"/><path d="M14 20l4-7 6 5 6-5 4 7v8a10 10 0 0 1-20 0z" fill="#8a4fd0" ` +
  `${st(2.5)}/><path d="M19 24l3 2M29 24l-3 2" ${st(2.5)}/><path d="M21 31h6" ${st(2.5)}/>`);

// ------------------------------------------------------------------------------------------------- the bubbles' choices
const chest = (body, lid, trim) => `<path d="M7 22h34v18a3 3 0 0 1-3 3H10a3 3 0 0 1-3-3z" fill="${body}" ${st()}/>` +
  `<path d="M7 22v-4a9 9 0 0 1 9-9h16a9 9 0 0 1 9 9v4z" fill="${lid}" ${st()}/><path d="M7 22h34" ${st()}/>` +
  `<rect x="20" y="18" width="8" height="9" rx="1.5" fill="${trim}" ${st(2)}/>`;
add("chest:small", `<g transform="translate(9 11) scale(.62)">${chest("#a8693a", "#c0804a", "#f2c14e")}</g>`);
add("chest:big", chest("#a8693a", "#c0804a", "#f2c14e") + `<path d="M7 31h34" stroke="#f2c14e" stroke-width="2.5"/>`);
add("chest:ornate", chest("#384f9c", "#4d68c0", "#f2c14e") + `<path d="M7 31h34M14 9.5v12.5M34 9.5v12.5" ` +
  `stroke="#f2c14e" stroke-width="2.5"/>`);
const torch = (lit) => `<path d="M17 20h14l-3 8h-8z" fill="#8f98a6" ${st()}/>` + bar("M24 28v14", "#6b7385", 5) +
  `<path d="M15 44h18" ${st(4)}/>` + (lit ? `<path d="M24 3c6 5 9 9 9 13a9 9 0 0 1-18 0c0-4 3-6 5-8 0 3 1 5 3 5 0-4 0-6 ` +
  `1-10z" fill="#ff8a2e" ${st(2.5)}/><path d="M24 11c2 2 4 4 4 6a4 4 0 0 1-8 0c0-2 2-4 4-6z" fill="#ffe08a"/>` :
  `<path d="M19 20c0-3 2-4 5-4s5 1 5 4" fill="#4a4f5c" ${st(2)}/><path d="M22 12c1-2 3-3 4-5M27 14c1-1 2-2 2-4" ` +
  `stroke="#9aa3b5" stroke-width="2" fill="none"/>`);
add("torch:lit", torch(true));
add("torch:unlit", torch(false));
const plate = (top) => `<rect x="6" y="30" width="36" height="10" rx="3" fill="#7a8394" ${st()}/>` +
  `<path d="M12 30c0-${top} 6-${top + 3} 12-${top + 3}s12 3 12 ${top + 3}z" fill="#f2b632" ${st()}/>`;
add("switch:once", plate(4) + `<path d="M24 4v12M19 11l5 5 5-5" stroke="${O}" stroke-width="3" fill="none"/>`);
add("switch:hold", plate(6) + `<path d="M24 18V6M19 11l5-5 5 5" stroke="${O}" stroke-width="3" fill="none"/>`);
add("switch:toggle", plate(5) + `<path d="M16 16V5M12 9l4-4 4 4M32 5v11M28 12l4 4 4-4" stroke="${O}" stroke-width="3" ` +
  `fill="none"/>`);
add("switch:big", `<rect x="3" y="28" width="42" height="13" rx="4" fill="#7a8394" ${st()}/><path d="M9 28c0-8 7-13 15-13` +
  `s15 5 15 13z" fill="#c0563a" ${st()}/><path d="M15 23h18" stroke="#f2c14e" stroke-width="3"/>`);
// The switches struck and shot, for good or on and off (their arrows)
const onOff = `<path d="M9 17V6M5 10l4-4 4 4M39 6v11M35 13l4 4 4-4" stroke="${O}" stroke-width="3" fill="none"/>`;
const crystal = `<path d="M13 44l3-9h16l3 9z" fill="#8f98a6" ${st()}/><path d="M24 3l10 14-10 20-10-20z" fill="#7fd6ff" ` +
  `${st()}/><path d="M24 3l-4 14 4 20 4-20z" fill="#e4f8ff"/><path d="M14 17h20M20 17l4-14 4 14M20 17l4 20 4-20" ` +
  `stroke="${O}" stroke-width="1.6" fill="none"/>`;
add("switch:crystal", crystal);
add("switch:crystal:toggle", crystal + onOff);
const eye = (metal) => `<path d="M24 3l21 21-21 21L3 24z" fill="${metal}" ${st()}/><path d="M9 24c6-9 24-9 30 0-6 9-24 9` +
  `-30 0z" fill="#ffffff" ${st(2.5)}/><circle cx="24" cy="24" r="6" fill="#6b4b2a" ${st(2)}/><ellipse cx="24" cy="24" ` +
  `rx="2" ry="4.5" fill="${O}"/>`;
add("switch:eye", eye("#f2c14e"));
add("switch:eye:toggle", eye("#c9d1dc") + onOff);

// The gate, and how it goes as it opens; the moving platform, and how its path goes
const bars = `<path d="M9 4h30v36H9z" fill="#2a3140"/>` + [15, 24, 33].map((x) => bar(`M${x} 6v33`, "#c9d1dc", 3)).join("") +
  bar("M10 15h28", "#c9d1dc", 2.5) + bar("M10 28h28", "#c9d1dc", 2.5);
const posts = `<path d="M3 4h7v40H3zM38 4h7v40h-7z" fill="#8f98a6" ${st(2.5)}/>`;
add("gate", bars + posts);
const goes = (d, x, y, deg) => bar(d, "#2f7de1", 3) + head(x, y, deg);
const small = (body, x, y, k) => `<g transform="translate(${x} ${y}) scale(${k})">${body}</g>`;
add("gate:up", small(bars + posts, 2, 17, 0.62) + goes("M40 40V14", 40, 11, -90));
add("gate:down", small(bars + posts, 2, 2, 0.62) + goes("M40 8V34", 40, 37, 90));
add("gate:aside", small(bars + posts, 9, 2, 0.62) + goes("M38 41H14", 11, 41, 180));
add("gate:away", `<g opacity=".35">${small(bars + posts, 6, 6, 0.75)}</g><path d="M12 38 36 10" ${st(4)}/>`);
const slab = (x, y, k) => small(`<path d="M0 6 14 0l14 6-14 6z" fill="#8fd16a" ${st(2.5)}/><path d="M0 6v7l14 6V12zM28 6v7l` +
  `-14 6V12z" fill="#b98a5a" ${st(2.5)}/>`, x, y, k);
add("platform", slab(6, 8, 1.28) + goes("M12 41h24", 38, 41, 0) + head(10, 41, 180));
const stops = (...at) => at.map(([x, y]) => `<circle cx="${x}" cy="${y}" r="4.5" fill="#ffd34d" ${st(2.5)}/>`).join("");
add("motion:path", `<path d="M9 38V24H26V38H40" fill="none" stroke="#2f7de1" stroke-width="3" stroke-dasharray="4 4"/>` +
  stops([9, 38], [26, 24], [40, 38]) + slab(3, 5, 0.6));
add("path:back", goes("M13 18H35", 38, 18, 0) + goes("M35 31H13", 10, 31, 180));
add("path:round", bar("M38 24A14 14 0 1 1 30 11", "#2f7de1", 3.5) + head(33, 12, 25) + stops([38, 26], [12, 31]));
const block = (s) => {
  const x = 24 - s / 2, y = 44 - s;
  return `<rect x="${x}" y="${y}" width="${s}" height="${s}" rx="3" fill="#9aa3b5" ${st()}/><path d="M${x + 4} ` +
    `${y + s / 2}h${s - 8}M${x + s / 2} ${y + 4}v${s / 2 - 4}" stroke="#6b7385" stroke-width="2.5"/>`;
};
add("block:small", block(18));
add("block:medium", block(28));
add("block:large", block(40));

// ------------------------------------------------------------------------------------------------- the map's
add("kind:dungeon", `<path d="M8 44V14h6v5h6v-5h8v5h6v-5h6v30z" fill="#9aa3b5" ${st()}/><path d="M19 44V33a5 5 0 0 1 10 ` +
  `0v11z" fill="#2a3140" ${st(2.5)}/><path d="M14 26h4M30 26h4" stroke="${O}" stroke-width="3"/>`);
add("kind:normal", `<path d="M3 42c8-6 34-6 42 0z" fill="#6cc35a" ${st()}/><path d="M14 38V25" stroke="${O}" ` +
  `stroke-width="5"/><path d="M14 38V25" stroke="#8a5a2e" stroke-width="2"/><circle cx="14" cy="18" r="9" ` +
  `fill="#3fa34d" ${st()}/><path d="M26 38V27l8-7 8 7v11z" fill="#f0dca8" ${st()}/><path d="M24 28l10-9 10 9" ` +
  `stroke="#c0563a" stroke-width="4" fill="none"/>`);
add("kind:indoors", `<path d="M8 44V22L24 8l16 14v22z" fill="#f0dca8" ${st()}/><path d="M4 24 24 6l20 18" ` +
  `stroke="${O}" stroke-width="8" fill="none"/><path d="M4 24 24 6l20 18" stroke="#c0563a" stroke-width="4" ` +
  `fill="none"/><rect x="19" y="29" width="10" height="15" rx="1.5" fill="#a8693a" ${st(2.5)}/>`);
add("music", `<path d="M18 36V10l22-5v25" fill="none" stroke="${O}" stroke-width="6"/><path d="M18 36V10l22-5v25" ` +
  `fill="none" stroke="#c9d0ff" stroke-width="2.5"/><ellipse cx="13" cy="37" rx="7" ` +
  `ry="5.5" fill="#7f8cff" ${st()}/><ellipse cx="35" cy="31" rx="7" ry="5.5" fill="#7f8cff" ${st()}/>`);
add("room", `<rect x="6" y="8" width="36" height="32" rx="3" fill="#c9b98c" ${st()}/><path d="M6 20h36M18 8v32M30 8v32` +
  `M6 30h36" stroke="#a8986c" stroke-width="2"/>`);
add("cat:doors", ART["door:door"].replace(/^<svg[^>]*>|<\/svg>$/g, ""));
add("cat:puzzles", ART["rule"].replace(/^<svg[^>]*>|<\/svg>$/g, ""));

for (const [name, s] of Object.entries(ART)) {
  if (name.startsWith("cat:") && hasArt(name)) continue;  // (the palette's own, when the make lane drew it)
  registerArt(name, s);
}

// ------------------------------------------------------------------------------------------------- an item's picture

// The game's items by their GI_ names, and a pot's, a crate's or a pickup's drops, as the pictures above
const GI_ART = {
  GI_RUPEE_GREEN: "rupee_green", GI_RUPEE_BLUE: "rupee_blue", GI_RUPEE_10: "rupee_10", GI_RUPEE_RED: "rupee_red",
  GI_RUPEE_PURPLE: "rupee_purple", GI_RUPEE_SILVER: "rupee_silver", GI_RUPEE_HUGE: "rupee_huge",
  GI_RECOVERY_HEART: "heart", GI_HEART_PIECE: "heart_piece", GI_HEART_CONTAINER: "heart_container",
  GI_MAGIC_JAR_SMALL: "magic_small", GI_MAGIC_JAR_BIG: "magic_big", GI_KEY_SMALL: "small_key", GI_KEY_BOSS: "boss_key",
  GI_MAP: "map", GI_COMPASS: "compass", GI_ARROWS_10: "arrows", GI_ARROWS_30: "arrows", GI_ARROWS_40: "arrows",
  GI_ARROWS_50: "arrows", GI_ARROW_FIRE: "arrow_fire", GI_ARROW_ICE: "arrow_ice", GI_ARROW_LIGHT: "arrow_light",
  GI_BOMBS_5: "bombs", GI_BOMBS_10: "bombs", GI_BOMBS_20: "bombs", GI_BOMBS_30: "bombs", GI_BOMBS_1: "bombs",
  GI_BOMBCHUS_5: "bombchus", GI_BOMBCHUS_10: "bombchus", GI_BOMBCHUS_20: "bombchus", GI_BOMBCHUS_1: "bombchus",
  GI_DEKU_NUTS_5: "deku_nuts", GI_DEKU_NUTS_10: "deku_nuts", GI_DEKU_NUTS_1: "deku_nuts", GI_DEKU_STICKS_1: "deku_stick",
  GI_MAGIC_BEANS: "magic_beans", GI_POWDER_KEG: "powder_keg", GI_SWORD_KOKIRI: "sword", GI_SWORD_RAZOR: "sword",
  GI_SWORD_GILDED: "sword", GI_SHIELD_HERO: "shield", GI_SHIELD_MIRROR: "shield", GI_BOTTLE: "bottle",
  GI_POTION_RED_BOTTLE: "potion_red", GI_POTION_RED: "potion_red", GI_POTION_GREEN: "potion_green",
  GI_POTION_BLUE: "potion_blue", GI_MILK_BOTTLE: "milk", GI_MILK: "milk", GI_CHATEAU: "chateau", GI_HOOKSHOT: "hookshot",
  GI_LENS_OF_TRUTH: "lens", GI_QUIVER_30: "quiver", GI_QUIVER_40: "quiver", GI_QUIVER_50: "quiver",
  GI_BOMB_BAG_20: "bomb_bag", GI_BOMB_BAG_30: "bomb_bag", GI_BOMB_BAG_40: "bomb_bag", GI_WALLET_ADULT: "wallet",
  GI_WALLET_GIANT: "wallet", GI_BOMBERS_NOTEBOOK: "notebook", GI_MOONS_TEAR: "moons_tear",
  GI_PICTOGRAPH_BOX: "pictograph", GI_FAIRY: "fairy", GI_CHATEAU_BOTTLE: "chateau", GI_SPRING_WATER: "bottle",
  GI_HOT_SPRING_WATER: "bottle", GI_SWORD_GREAT_FAIRY: "sword", GI_ICE_TRAP: "ice_trap", GI_TINGLE_MAP_CLOCK_TOWN: "map",
  GI_TINGLE_MAP_WOODFALL: "map", GI_TINGLE_MAP_SNOWHEAD: "map", GI_TINGLE_MAP_ROMANI_RANCH: "map",
  GI_TINGLE_MAP_GREAT_BAY: "map", GI_TINGLE_MAP_STONE_TOWER: "map",
};
const DROP_ART = {
  nothing: "nothing", rupee_green: "rupee_green", rupee_blue: "rupee_blue", rupee_red: "rupee_red",
  rupee_purple: "rupee_purple", rupee_huge: "rupee_huge", heart: "heart", hearts_3: "hearts_3",
  heart_piece: "heart_piece", magic_small: "magic_small", magic_big: "magic_big", fairy: "fairy",
  deku_nuts: "deku_nuts", deku_nut: "deku_nuts", bombs: "bombs", deku_stick: "deku_stick", arrows_10: "arrows",
  arrows_30: "arrows", small_key: "small_key",
};

// item:<name> (and the GI_ name after a slash, for its own picture from the ROM) for one of the game's items (a GI_ name)
// or a drop's key; a mask's or another's: the general pictures
export function itemArt(name) {
  if (typeof name !== "string") return "item:nothing";
  if (GI_ART[name]) return `item:${GI_ART[name]}/${name}`;
  if (DROP_ART[name]) return "item:" + DROP_ART[name];
  if (/^GI_MASK_/.test(name)) return "item:mask/" + name;
  if (/^GI_(RUPEE)/.test(name)) return "item:rupee_green/" + name;
  if (/^GI_/.test(name)) return "item:item/" + name;
  return "item:item";
}

// The treasures a maker wants most, first in a chest's bubble (the rest of COMMON_CHEST behind its More items)
export const FEW_CHEST = ["GI_RUPEE_GREEN", "GI_RUPEE_BLUE", "GI_RUPEE_RED", "GI_RUPEE_PURPLE", "GI_KEY_SMALL",
  "GI_KEY_BOSS", "GI_MAP", "GI_COMPASS", "GI_RECOVERY_HEART", "GI_HEART_PIECE", "GI_HEART_CONTAINER", "GI_BOMBS_10"];

// The chest's few dozen common items, each its picture
export const COMMON_CHEST = ["GI_RUPEE_GREEN", "GI_RUPEE_BLUE", "GI_RUPEE_RED", "GI_RUPEE_PURPLE", "GI_RUPEE_SILVER",
  "GI_RUPEE_HUGE", "GI_KEY_SMALL", "GI_KEY_BOSS", "GI_MAP", "GI_COMPASS", "GI_RECOVERY_HEART", "GI_HEART_PIECE",
  "GI_HEART_CONTAINER", "GI_MAGIC_JAR_SMALL", "GI_MAGIC_JAR_BIG", "GI_ARROWS_10", "GI_ARROWS_30", "GI_BOMBS_5",
  "GI_BOMBS_10", "GI_BOMBCHUS_10", "GI_DEKU_NUTS_5", "GI_DEKU_STICKS_1", "GI_MAGIC_BEANS", "GI_POWDER_KEG",
  "GI_BOTTLE", "GI_POTION_RED", "GI_HOOKSHOT", "GI_LENS_OF_TRUTH", "GI_ARROW_FIRE", "GI_ARROW_ICE", "GI_ARROW_LIGHT",
  "GI_SWORD_RAZOR", "GI_SHIELD_MIRROR", "GI_QUIVER_40", "GI_BOMB_BAG_30", "GI_WALLET_ADULT", "GI_ICE_TRAP"];
