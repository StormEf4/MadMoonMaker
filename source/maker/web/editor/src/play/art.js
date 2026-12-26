// Test-play's pictures (src/ui/art.js), the editor's own on a 48 by 48 grid, in currentColor where they sit on the top
// bar and the play view's buttons: Play, a room to play, the start, Restart, the keys and a game pad (a plain pad of
// our own drawing, no console's), what comes from an emulator's settings, and the game stopped.
import { registerArt } from "../ui/art.js";

const svg = (inner) => `<svg viewBox="0 0 48 48" xmlns="http://www.w3.org/2000/svg">${inner}</svg>`;
const line = (d, w = 3.5) => `<path d="${d}" fill="none" stroke="currentColor" stroke-width="${w}" ` +
  `stroke-linecap="round" stroke-linejoin="round"/>`;
const soft = (d, w = 3.5) => `<path d="${d}" fill="currentColor" fill-opacity="0.18" stroke="currentColor" ` +
  `stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round"/>`;

// (the keys and a pad twice: play:keys and play:pad are the game's own buttons in its look, src/look/icons.js; the other
// two stay a keyboard and a pad)
const KEYS = soft("M4 14h40v22H4z", 3) + line("M10 20h3M17 20h3M24 20h3M31 20h3M38 20h0M12 26h3M19 26h3" +
  "M26 26h3M33 26h3M16 31h16", 3);
const PAD = soft("M8 17c-4 0-6 6-6 13 0 6 3 9 6 9 4 0 6-6 9-6h14c3 0 5 6 9 6 3 0 6-3 6-9 0-7-2-13-6-13z", 3) +
  line("M13 24v8M9 28h8", 3.2) + `<circle cx="33" cy="25" r="2.4" fill="currentColor"/>` +
  `<circle cx="38" cy="30" r="2.4" fill="currentColor"/>`;

const ART = {
  "play:play": svg(`<path d="M15 9.5v29l24-14.5z" fill="currentColor" stroke="currentColor" stroke-width="3.5" ` +
                   `stroke-linejoin="round"/>`),
  "play:room": svg(soft("M5 9h30v30H5z", 3.2) + `<path d="M28 20v18l15-9z" fill="currentColor" stroke="currentColor" ` +
                   `stroke-width="3" stroke-linejoin="round"/>`),
  "play:start": svg(line("M10 42V6", 3.8) + soft("M10 8h22l-5 7 5 7H10", 3.2) +
                    `<path d="M28 28v16l13-8z" fill="currentColor" stroke="currentColor" stroke-width="3" ` +
                    `stroke-linejoin="round"/>`),
  "play:restart": svg(line("M38 24a14 14 0 1 1-4.1-9.9", 4) + line("M35 6v9h-9", 4)),
  "play:back": svg(soft("M18 10h22v28H18z", 3) + line("M30 24H6M13 17l-7 7 7 7", 3.5)),
  "play:keys": svg(KEYS),
  "play:pad": svg(PAD),
  "play:keyboard": svg(KEYS),
  "play:gamepad": svg(PAD),
  "play:from": svg(soft("M6 8h36v24H6z", 3) + line("M16 40h16M24 32v8", 3) + line("M24 13v11M18 19l6 6 6-6", 3.2)),
  "play:stopped": svg(`<circle cx="24" cy="24" r="18" fill="currentColor" fill-opacity="0.16" stroke="currentColor" ` +
                      `stroke-width="3.5"/>` + line("M18 17v14M30 17v14", 4.5)),
};

for (const [name, s] of Object.entries(ART)) registerArt(name, s);
