// The editor's mark: a plain gold moon, its own drawing ("moon", and "moon:night" as the welcome's picture has it). Once
// the maker's copy of the game is chosen both are its own moon (models/icons.js), drawn from it.
import { registerArt } from "./art.js";

const MOON = `<svg viewBox="0 0 48 48" xmlns="http://www.w3.org/2000/svg"><defs><radialGradient id="mark-moon" cx="0.36" ` +
  `cy="0.34" r="0.72"><stop offset="0" stop-color="#ffe49a"/><stop offset="0.62" stop-color="#f0be45"/><stop ` +
  `offset="1" stop-color="#d39a30"/></radialGradient></defs><circle cx="24" cy="24" r="19" fill="url(#mark-moon)"/>` +
  `<circle cx="31" cy="15.5" r="4" fill="#d99f34"/><circle cx="34" cy="29" r="2.6" fill="#d99f34"/><circle cx="19" ` +
  `cy="33" r="3.2" fill="#dda53b"/><circle cx="14" cy="21" r="1.8" fill="#dda53b"/></svg>`;
registerArt("moon", MOON);
registerArt("moon:night", MOON);
