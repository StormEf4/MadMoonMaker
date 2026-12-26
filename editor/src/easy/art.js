// The frame's pictures (EASY.md, "Shared pieces": src/ui/art.js), the editor's own, on a 48 by 48 grid: the top bar's
// and the menu's (in currentColor, so they follow the text on light and dark panels), a dungeon's kinds, the hints'
// marks, the game file and the copy of the game, Help's how-tos and the tour's steps (in fixed colours with a dark
// outline). Named "ui:<name>", "help:<name>" and "tour:<name>", so another lane can show one by name.
import { registerArt } from "../ui/art.js";

const svg = (inner) => `<svg viewBox="0 0 48 48" xmlns="http://www.w3.org/2000/svg">${inner}</svg>`;
const line = (d, w = 3.5) => `<path d="${d}" fill="none" stroke="currentColor" stroke-width="${w}" ` +
  `stroke-linecap="round" stroke-linejoin="round"/>`;
const soft = (d, w = 3.5) => `<path d="${d}" fill="currentColor" fill-opacity="0.18" stroke="currentColor" ` +
  `stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round"/>`;

const ART = {
  // The top bar and the menu
  "ui:menu": svg(line("M10 14h28M10 24h28M10 34h28", 4.5)),
  "ui:undo": svg(line("M19 9 9 19l10 10") + line("M10 19h17a10 10 0 0 1 0 20h-6")),
  "ui:redo": svg(line("M29 9l10 10-10 10") + line("M38 19H21a10 10 0 0 0 0 20h6")),
  "ui:map": svg(soft("M5 9h16v14H5z", 3) + soft("M27 9h16v14H27z", 3) + soft("M14 29h20v12H14z", 3) +
                line("M21 16h6M24 23v6", 3.5)),
  "ui:back": svg(soft("M18 10h22v28H18z", 3) + line("M30 24H6M13 17l-7 7 7 7", 3.5)),
  "ui:sound-on": svg(soft("M7 18h8l10-8v28l-10-8H7z") + line("M31 18a8 8 0 0 1 0 12M36 12a15 15 0 0 1 0 24")),
  "ui:sound-off": svg(soft("M7 18h8l10-8v28l-10-8H7z") + line("M32 18l10 12M42 18 32 30")),
  "ui:help": svg(`<circle cx="24" cy="24" r="18" fill="currentColor" fill-opacity="0.16" stroke="currentColor" ` +
                 `stroke-width="3.5"/>` + line("M18.5 19.5a5.5 5.5 0 1 1 8 4.9c-1.7.9-2.5 2-2.5 3.6v.5", 3.8) +
                 `<circle cx="24" cy="34.5" r="2.6" fill="currentColor"/>`),
  "ui:build": svg(`<path d="M20 14 28 6l14 14-8 8z" fill="currentColor" stroke="currentColor" stroke-width="3" ` +
                  `stroke-linejoin="round"/>` + line("M27 21 9 39", 6)),
  "ui:new": svg(soft("M12 5h16l9 9v29H12z", 3.2) + line("M28 5v9h9", 3) + line("M24.5 21v14M17.5 28h14", 3.5)),
  "ui:open": svg(soft("M5 13h14l4 4h20v22H5z", 3.2) + line("M5 21h38", 3)),
  "ui:save": svg(soft("M6 30v10h36V30", 3.2) + line("M24 6v24M15 21l9 9 9-9", 3.8)),
  "ui:save-as": svg(soft("M6 30v10h28", 3.2) + line("M20 6v22M12 20l8 8 8-8", 3.6) +
                    line("M33 37l9-9 4 4-9 9h-4z", 2.8)),
  "ui:examples": svg(soft("M14 6h26v26H14z", 3) + soft("M8 12h26v26H8z", 3) + line("M14 30l6-7 5 5 4-4 5 6", 2.8)),
  "ui:settings": svg(soft("M10 5h24v38H10z", 3.2) + line("M16 15h12M16 23h12M16 31h7", 3) +
                     line("M31 40l12-12 4 4-12 12h-4z", 2.8)),
  "ui:advanced": svg(line("M8 13h32M8 24h32M8 35h32", 3) + `<circle cx="17" cy="13" r="4.5" fill="currentColor"/>` +
                     `<circle cx="31" cy="24" r="4.5" fill="currentColor"/><circle cx="21" cy="35" r="4.5" ` +
                     `fill="currentColor"/>`),
  "ui:simple": svg(soft("M6 8h36v32H6z", 3.2) + `<circle cx="17" cy="20" r="4" fill="currentColor"/>` +
                   line("M6 34l11-9 8 7 6-5 11 9", 3)),
  "ui:theme": svg(`<circle cx="24" cy="24" r="15" fill="none" stroke="currentColor" stroke-width="3.5"/>` +
                  `<path d="M24 9a15 15 0 0 1 0 30z" fill="currentColor"/>`),
  "ui:look": svg(soft("M8 9h32v30H8z", 3.4) + line("M8 18h32M14 25h12M14 32h20", 3.2)),
  "ui:disc": svg(soft("M24 6a18 18 0 1 0 0 36a18 18 0 1 0 0-36z", 3.4) + line("M24 19a5 5 0 1 0 0 10a5 5 0 1 0 0-10z", 3.2) +
                 line("M13.5 19.5a11.5 11.5 0 0 1 6-6.5", 3)),
  "ui:room-add": svg(soft("M5 11h26v26H5z", 3.2) + line("M39 15v16M31 23h16", 4)),
  "ui:pencil": svg(line("M10 38l3-10 20-20 7 7-20 20z", 3.2) + line("M28 13l7 7", 3)),
  "ui:close": svg(line("M13 13l22 22M35 13 13 35", 4)),
  "ui:check": svg(line("M10 25l9 9 19-20", 4.5)),
  "ui:chevron": svg(line("M15 19l9 9 9-9", 4)),
  "ui:copy": svg(`<rect x="7" y="6" width="34" height="36" rx="5" fill="#5b6fd6" stroke="#25306e" ` +
                 `stroke-width="3"/><circle cx="24" cy="24" r="11" fill="#e9ecff" stroke="#25306e" ` +
                 `stroke-width="2.5"/><circle cx="24" cy="24" r="3.2" fill="#25306e"/>` +
                 `<path d="M15 16a12 12 0 0 1 6-4.5" fill="none" stroke="#fff" stroke-width="2.4" ` +
                 `stroke-linecap="round"/>`),
  "ui:game-file": svg(`<path d="M10 4h19l9 9v31H10z" fill="#e9f5f3" stroke="#1d5b56" stroke-width="3" ` +
                      `stroke-linejoin="round"/><path d="M29 4v9h9" fill="none" stroke="#1d5b56" stroke-width="3" ` +
                      `stroke-linejoin="round"/><rect x="15" y="19" width="9" height="8" fill="#3fa395" ` +
                      `stroke="#1d5b56" stroke-width="2"/><rect x="24" y="27" width="9" height="9" fill="#d9a441" ` +
                      `stroke="#1d5b56" stroke-width="2"/><rect x="15" y="27" width="9" height="9" fill="#8bbf73" ` +
                      `stroke="#1d5b56" stroke-width="2"/>`),
  "ui:play-copy": svg(`<path d="M10 4h19l9 9v31H10z" fill="#eef0ff" stroke="#2c3778" stroke-width="3" ` +
                      `stroke-linejoin="round"/><path d="M29 4v9h9" fill="none" stroke="#2c3778" stroke-width="3" ` +
                      `stroke-linejoin="round"/><circle cx="24" cy="28" r="9.5" fill="#5b6fd6" stroke="#2c3778" ` +
                      `stroke-width="2.5"/><path d="M21.5 23.2v9.6l8-4.8z" fill="#fff"/>`),
  "ui:clock-runs": svg(`<circle cx="24" cy="24" r="18.5" fill="#fff6dc" stroke="#6b4a10" stroke-width="3"/>` +
                       `<path d="M24 12v12l8 6" fill="none" stroke="#a0412d" stroke-width="3.5" ` +
                       `stroke-linecap="round" stroke-linejoin="round"/>`),
  "ui:clock-still": svg(`<circle cx="24" cy="24" r="18.5" fill="#dfe8f5" stroke="#33404f" stroke-width="3"/>` +
                        `<path d="M18.5 16v16M29.5 16v16" stroke="#33404f" stroke-width="5" stroke-linecap="round"/>`),
  "ui:start": svg(`<path d="M24 5 39 36 24 28 9 36z" fill="#3ddc84" stroke="#14532d" stroke-width="3" ` +
                  `stroke-linejoin="round"/>`),

  // A dungeon's kinds
  "ui:kind-dungeon": svg(`<path d="M9 42V15h5v-5h5v5h4v-5h5v5h4v-5h5v5h3v27z" fill="#8796a8" stroke="#2b3442" ` +
                         `stroke-width="3" stroke-linejoin="round"/><path d="M19 42V31a5 5 0 0 1 10 0v11z" ` +
                         `fill="#3a2a1a" stroke="#2b3442" stroke-width="2.5"/><path d="M16 22h4M28 22h4" ` +
                         `stroke="#2b3442" stroke-width="3" stroke-linecap="round"/>`),
  "ui:kind-house": svg(`<path d="M8 22 24 8l16 14v20H8z" fill="#e2b778" stroke="#5c3c14" stroke-width="3" ` +
                       `stroke-linejoin="round"/><path d="M5 24 24 7l19 17" fill="none" stroke="#a0412d" ` +
                       `stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round"/><rect x="20" y="29" ` +
                       `width="8" height="13" fill="#6b3f1d" stroke="#5c3c14" stroke-width="2"/>`),
  "ui:kind-town": svg(`<path d="M4 28 14 19l10 9v14H4z" fill="#e2b778" stroke="#5c3c14" stroke-width="2.8" ` +
                      `stroke-linejoin="round"/><path d="M22 22 33 11l11 11v20H22z" fill="#c9d4e0" stroke="#33404f" ` +
                      `stroke-width="2.8" stroke-linejoin="round"/><path d="M11 42v-7h6v7M30 42v-8h6v8" ` +
                      `fill="none" stroke="#33404f" stroke-width="2.5"/>`),
  "ui:kind-field": svg(`<path d="M2 40c8-10 16-12 24-6s14 2 20-4v14H2z" fill="#7cbf6a" stroke="#28572a" ` +
                       `stroke-width="2.8" stroke-linejoin="round"/><path d="M30 31V22" stroke="#5c3c14" ` +
                       `stroke-width="3.5"/><circle cx="30" cy="16" r="9" fill="#4f9a4f" stroke="#28572a" ` +
                       `stroke-width="2.8"/><circle cx="12" cy="11" r="5" fill="#f3c44f" stroke="#8a6410" ` +
                       `stroke-width="2.4"/>`),

  // The hints' marks
  "ui:hint-ok": svg(`<circle cx="24" cy="24" r="18" fill="#3f9a5e" stroke="#1f5733" stroke-width="3"/>` +
                    `<path d="M15 25l6.5 6.5L34 18" fill="none" stroke="#fff" stroke-width="4.5" ` +
                    `stroke-linecap="round" stroke-linejoin="round"/>`),
  "ui:hint-warn": svg(`<path d="M24 5 44 41H4z" fill="#f0b03c" stroke="#7a5000" stroke-width="3" ` +
                      `stroke-linejoin="round"/><path d="M24 17v11" stroke="#3d2800" stroke-width="4.5" ` +
                      `stroke-linecap="round"/><circle cx="24" cy="34.5" r="2.8" fill="#3d2800"/>`),
  "ui:hint-error": svg(`<circle cx="24" cy="24" r="18" fill="#d2483b" stroke="#7a1d14" stroke-width="3"/>` +
                       `<path d="M24 14v12" stroke="#fff" stroke-width="4.5" stroke-linecap="round"/>` +
                       `<circle cx="24" cy="33" r="2.8" fill="#fff"/>`),

  // Help's how-tos
  "help:put": svg(`<rect x="4" y="22" width="40" height="22" rx="3" fill="#3f6f74" stroke="#173236" ` +
                  `stroke-width="2.5"/><rect x="5" y="4" width="16" height="16" rx="3" fill="#f3e7c8" ` +
                  `stroke="#5c4a1e" stroke-width="2.5"/><path d="M9 11h8v6H9zM8 9h10" fill="#c98a3c" ` +
                  `stroke="#5c4a1e" stroke-width="2"/><path d="M13 20c0 6 6 8 12 10" fill="none" stroke="#f3e7c8" ` +
                  `stroke-width="2.5" stroke-dasharray="3 3"/><path d="M27 26l10 4-4.5 1.5L35 36l-2.5 1-2.5-4.5-3 ` +
                  `3z" fill="#fff" stroke="#173236" stroke-width="2" stroke-linejoin="round"/>`),
  "help:raise": svg(`<path d="M4 42V34h13v-8h13v-8h14v24z" fill="#cdb684" stroke="#4d3c18" stroke-width="2.8" ` +
                    `stroke-linejoin="round"/><path d="M4 34h13M17 26h13M30 18h14" stroke="#fff3d6" ` +
                    `stroke-width="2"/><path d="M12 22V6M6 12l6-6 6 6" fill="none" stroke="#2f8a6e" ` +
                    `stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>`),
  "help:connect": svg(`<rect x="3" y="30" width="16" height="7" rx="2" fill="#c33f3f" stroke="#4d1414" ` +
                      `stroke-width="2.5"/><rect x="6" y="26" width="10" height="5" rx="1.5" fill="#e76a6a" ` +
                      `stroke="#4d1414" stroke-width="2"/><path d="M30 42V14a7 7 0 0 1 14 0v28z" fill="#8a5a30" ` +
                      `stroke="#3b230d" stroke-width="2.6"/><path d="M34 42V20M40 42V20" stroke="#3b230d" ` +
                      `stroke-width="2"/><path d="M14 24C16 10 26 8 30 16" fill="none" stroke="#2f9c90" ` +
                      `stroke-width="3.5" stroke-linecap="round" stroke-dasharray="1 6"/>`),
  "help:room": svg(`<rect x="3" y="10" width="19" height="28" rx="2" fill="#3f6f74" stroke="#173236" ` +
                   `stroke-width="2.6"/><rect x="26" y="10" width="19" height="28" rx="2" fill="#9db389" ` +
                   `stroke="#2f4a22" stroke-width="2.6"/><rect x="20" y="20" width="8" height="8" fill="#d9a441" ` +
                   `stroke="#5c3c14" stroke-width="2"/><path d="M35.5 18v12M29.5 24h12" stroke="#fff" ` +
                   `stroke-width="3.2" stroke-linecap="round"/>`),
  "help:build": svg(`<path d="M24 6h13l7 7v29H24z" fill="#e9f5f3" stroke="#1d5b56" stroke-width="2.6" ` +
                    `stroke-linejoin="round"/><rect x="28" y="20" width="6" height="6" fill="#3fa395"/>` +
                    `<rect x="34" y="26" width="6" height="6" fill="#d9a441"/><rect x="28" y="26" width="6" ` +
                    `height="6" fill="#8bbf73"/><path d="M5 18l7-7 10 10-7 7z" fill="#596a7d" stroke="#1f2833" ` +
                    `stroke-width="2.4" stroke-linejoin="round"/><path d="M11 23 4 40" stroke="#8a5a30" ` +
                    `stroke-width="4.5" stroke-linecap="round"/>`),

  // The tour (tour.js): its sign in the menu and Help, its start in the welcome, and each step's picture
  "ui:tour": svg(`<path d="M7 41c7-1 7-10 15-10s7-8 13-9" fill="none" stroke="currentColor" stroke-width="3.4" ` +
                 `stroke-linecap="round" stroke-dasharray="0.5 6.5"/><circle cx="7" cy="41" r="4" fill="currentColor"/>` +
                 line("M35 24V5", 3.5) + soft("M35 6h9l-3 5 3 5h-9z", 3)),
  "tour:start": svg(`<path d="M6 42c8-1 8-11 16-11s8-9 14-10" fill="none" stroke="#e8d4a0" stroke-width="5" ` +
                    `stroke-linecap="round"/><path d="M6 42c8-1 8-11 16-11s8-9 14-10" fill="none" stroke="#5c4a1e" ` +
                    `stroke-width="2.2" stroke-linecap="round" stroke-dasharray="0.5 5.5"/><circle cx="6" cy="42" ` +
                    `r="4" fill="#3f9a5e" stroke="#1f5733" stroke-width="2"/><path d="M36 24V4" stroke="#33404f" ` +
                    `stroke-width="3.4" stroke-linecap="round"/><path d="M36 5h10l-3.5 5.5L46 16H36z" fill="#2f9c90" ` +
                    `stroke="#134a44" stroke-width="2.4" stroke-linejoin="round"/>`),
  "tour:room": svg(`<rect x="16" y="5" width="28" height="25" rx="3" fill="#3f6f74" stroke="#173236" ` +
                   `stroke-width="2.6"/><path d="M16 13.5h28M16 21.5h28M25.5 5v25M34.5 5v25" stroke="#6b9ea2" ` +
                   `stroke-width="1.6"/><rect x="3" y="5" width="9" height="38" rx="2.5" fill="#f3e7c8" ` +
                   `stroke="#5c4a1e" stroke-width="2.4"/><path d="M6 12h3M6 20h3M6 28h3M6 36h3" stroke="#c98a3c" ` +
                   `stroke-width="3" stroke-linecap="round"/><path d="M22 36l8-4 8 4-8 4z" fill="#e0b25a" ` +
                   `stroke="#5c3c14" stroke-width="2.2" stroke-linejoin="round"/><path d="M22 36v6l8 4v-6zM38 36v6l-8 ` +
                   `4v-6z" fill="#b5822f" stroke="#5c3c14" stroke-width="2.2" stroke-linejoin="round"/>`),
  "tour:chest": svg(`<circle cx="12" cy="9" r="5.5" fill="#f3c44f" stroke="#6e4f0a" stroke-width="2.4"/><circle ` +
                    `cx="12" cy="9" r="1.9" fill="#fff"/><path d="M17.5 7.5H38v5h-3v4h-3.5v-4H28v3h-3.5v-3h-7z" ` +
                    `fill="#f3c44f" stroke="#6e4f0a" stroke-width="2.2" stroke-linejoin="round"/><path d="M7 29h34v15H7z" ` +
                    `fill="#b8732f" stroke="#4a2a0c" stroke-width="2.8" stroke-linejoin="round"/><path d="M7 29c0-6 ` +
                    `5-9 17-9s17 3 17 9z" fill="#d99a46" stroke="#4a2a0c" stroke-width="2.8" stroke-linejoin="round"/>` +
                    `<rect x="20" y="27" width="8" height="8" rx="1.5" fill="#f3d36b" stroke="#4a2a0c" ` +
                    `stroke-width="2.2"/>`),
  "tour:lock": svg(`<path d="M9 44V17a15 15 0 0 1 30 0v27z" fill="#8a5a30" stroke="#3b230d" stroke-width="2.8" ` +
                   `stroke-linejoin="round"/><path d="M17 44V20M31 44V20" stroke="#3b230d" stroke-width="2"/>` +
                   `<path d="M18.5 29v-4.5a5.5 5.5 0 0 1 11 0V29" fill="none" stroke="#e9ecf2" stroke-width="3.4"/>` +
                   `<path d="M18.5 29v-4.5a5.5 5.5 0 0 1 11 0V29" fill="none" stroke="#33404f" stroke-width="1.2"/>` +
                   `<rect x="15" y="28" width="18" height="13" rx="2.5" fill="#f3c44f" stroke="#6e4f0a" ` +
                   `stroke-width="2.4"/><circle cx="24" cy="33.2" r="2" fill="#6e4f0a"/><path d="M24 34v3.6" ` +
                   `stroke="#6e4f0a" stroke-width="2.2" stroke-linecap="round"/>`),
  "tour:enemy": svg(`<path d="M13 35 38 10M35 35 10 10" stroke="#33404f" stroke-width="8.5" stroke-linecap="round"/>` +
                    `<path d="M13 35 38 10M35 35 10 10" stroke="#e3e9f0" stroke-width="4.5" stroke-linecap="round"/>` +
                    `<path d="M8 28l12 12M40 28 28 40" stroke="#6b3f1d" stroke-width="5" stroke-linecap="round"/>` +
                    `<path d="M8 28l12 12M40 28 28 40" stroke="#d99a46" stroke-width="2.2" stroke-linecap="round"/>` +
                    `<path d="M12.5 36 6 42.5M35.5 36l6.5 6.5" stroke="#3b230d" stroke-width="5" ` +
                    `stroke-linecap="round"/>`),
  "tour:done": svg(`<path d="M16 27 10 45l7-3 4 6 5-16zM32 27l6 18-7-3-4 6-5-16z" fill="#d2483b" ` +
                   `stroke="#6b1a12" stroke-width="2.4" stroke-linejoin="round"/><circle cx="24" cy="19" r="15" ` +
                   `fill="#f3c44f" stroke="#6e4f0a" stroke-width="2.8"/><path d="M24 9.5l2.9 6 6.6.8-4.9 4.5 1.3 6.5L24 ` +
                   `24l-5.9 3.3 1.3-6.5-4.9-4.5 6.6-.8z" fill="#fff6d6" stroke="#6e4f0a" stroke-width="1.8" ` +
                   `stroke-linejoin="round"/>`),
  "ui:point": svg(line("M7 24h30M27 13l11 11-11 11", 5.5)),
  "ui:show-me": svg(`<circle cx="21" cy="21" r="13" fill="currentColor" fill-opacity="0.16" stroke="currentColor" ` +
                    `stroke-width="3.5"/>` + line("M30.5 30.5 42 42", 5) + `<circle cx="21" cy="21" r="4" ` +
                    `fill="currentColor"/>`),
};

for (const [name, s] of Object.entries(ART)) registerArt(name, s);
