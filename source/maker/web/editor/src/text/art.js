// The words' pictures for simple mode (src/ui/art.js): each kind of box a message is shown in (box:plain, box:tatl,
// box:sign, box:top, box:bottom), as a little screen with its box where the game shows it; the writer's own buttons
// (text:newbox, text:name). Our own drawings, on a 48 by 48 grid.
import { registerArt } from "../ui/art.js";
import { svg } from "../people/art.js";

// A little screen (the game's view) and its box at a height, in a colour
const screen = (y, fill, extra = "") => svg(`<rect x="3" y="7" width="42" height="34" rx="4" fill="#8fc7a5"/>
  <rect x="8" y="${y}" width="32" height="11" rx="3" fill="${fill}" stroke-width="2"/>
  <path d="M12 ${y + 4}h16M12 ${y + 7.5}h10" fill="none" stroke="#ffffff" stroke-width="1.8"/>${extra}`);

registerArt("box:plain", screen(27, "#1d2330"));
registerArt("box:bottom", screen(27, "#1d2330", `<path d="M24 44l-3-3h6z" fill="#1d2330" stroke-width="1"/>`));
registerArt("box:top", screen(11, "#1d2330", `<path d="M24 4l-3 3h6z" fill="#1d2330" stroke-width="1"/>`));
registerArt("box:tatl", screen(27, "#1e3a8a", `<circle cx="37" cy="16" r="4" fill="#fff6a0" stroke-width="1.6"/>
  <path d="M32 12l-3-3M42 12l3-3M37 10V6" fill="none" stroke="#fff6a0" stroke-width="1.6"/>`));
registerArt("box:sign", svg(`<rect x="3" y="7" width="42" height="34" rx="4" fill="#8fc7a5"/>
  <rect x="8" y="27" width="32" height="11" rx="2" fill="#8a5a2e" stroke-width="2"/>
  <path d="M12 31h16M12 34.5h10" fill="none" stroke="#ffe7c4" stroke-width="1.8"/>
  <path d="M24 12v9" fill="none" stroke-width="3"/><rect x="16" y="11" width="16" height="7" rx="1" fill="#c98a4b"
  stroke-width="2"/>`));
registerArt("box:title", svg(`<rect x="3" y="7" width="42" height="34" rx="4" fill="#8fc7a5"/>
  <path d="M10 24h28" fill="none" stroke="#ffffff" stroke-width="4"/>`));
registerArt("text:newbox", svg(`<rect x="6" y="6" width="36" height="14" rx="3" fill="#1d2330"/>
  <rect x="6" y="28" width="36" height="14" rx="3" fill="#1d2330"/><path d="M24 20v6M20 23l4 4 4-4" fill="none"
  stroke="#1d6b67" stroke-width="3"/>`));
registerArt("text:name", svg(`<rect x="4" y="10" width="40" height="28" rx="5" fill="#ffffff"/>
  <path d="M4 15a5 5 0 0 1 5-5h30a5 5 0 0 1 5 5v4H4z" fill="#4fbf5a"/><path d="M12 27h24M12 32h14" fill="none"
  stroke-width="2.5"/>`));
