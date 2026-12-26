// The temples' emblems on the welcome's cards: the editor's own drawings (a tree over a pool, a snowy peak, waves, a
// tower with its reflection upside down; a hollow trunk, a cave of teeth, a whale, a house in the wood, a flame in a
// ring, a drop over steps, an eye over a boat, a sun over a shrine, a keep on a rock), in fixed colours that read on
// the plan's stage.
import { registerArt } from "../ui/art.js";

const svg = (body) => `<svg viewBox="0 0 48 48" fill="none" stroke-linecap="round" stroke-linejoin="round">${body}</svg>`;

registerArt("temple:woodfall", svg(`
  <ellipse cx="24" cy="39" rx="18" ry="5" fill="#5b4a86"/>
  <path d="M21 38c1-6 1-11-1-16h8c-2 5-2 10-1 16z" fill="#8a6240" stroke="#3d2a1c" stroke-width="1.6"/>
  <path d="M24 5c8 0 15 5 15 11 0 5-6 8-15 8S9 21 9 16C9 10 16 5 24 5z" fill="#5f9a56" stroke="#24452a" stroke-width="1.6"/>
  <path d="M15 14c2-3 5-4 8-4" stroke="#a7d493" stroke-width="2"/>`));
registerArt("temple:snowhead", svg(`
  <path d="M4 41 20 10l8 13 4-6 12 24z" fill="#6f86ad" stroke="#2a3653" stroke-width="1.6"/>
  <path d="m20 10-7 14 4-2 3 4 4-4 3 2z" fill="#f2f7ff"/>
  <path d="m32 17-4 8 3-1 2 3 3-2z" fill="#f2f7ff"/>
  <path d="M38 6v6M35 9h6M9 14v4M7 16h4" stroke="#cfe0ff" stroke-width="1.6"/>`));
registerArt("temple:greatbay", svg(`
  <path d="M6 20c5-9 15-12 22-6 5 4 4 11-1 12-4 1-7-3-4-6" stroke="#7fd0dc" stroke-width="3.4"/>
  <path d="M6 20c-1 5-2 9-2 13h40c-8-1-14-3-17-7" fill="#2f7f97" stroke="#7fd0dc" stroke-width="1.6"/>
  <path d="M4 38c4-3 7-3 11 0s7 3 11 0 7-3 11 0 5 2 7 1" stroke="#a9e4ea" stroke-width="2.4"/>`));
registerArt("temple:stonetower", svg(`
  <path d="M16 23V9h4v3h3V9h3v3h3V9h4v14z" fill="#c9b183" stroke="#4a3b23" stroke-width="1.6"/>
  <path d="M16 25v14h4v-3h3v3h3v-3h3v3h4V25z" fill="#86759f" stroke="#372c4b" stroke-width="1.6"/>
  <path d="M8 24h32" stroke="#efe0b8" stroke-width="2"/>
  <path d="M23 23v-5h3v5zM23 25v5h3v-5z" fill="#2e2536"/>`));
registerArt("temple:dekutree", svg(`
  <path d="M10 42c4-4 5-10 5-20h18c0 10 1 16 5 20z" fill="#8a6240" stroke="#3d2a1c" stroke-width="1.6"/>
  <path d="M24 4c10 0 17 5 17 11 0 6-7 9-17 9S7 21 7 15C7 9 14 4 24 4z" fill="#4f8a4a" stroke="#24452a" stroke-width="1.6"/>
  <path d="M20 42v-7c0-3 2-5 4-5s4 2 4 5v7z" fill="#2a1c14"/>
  <path d="M13 13c3-4 7-5 11-5" stroke="#9fd08b" stroke-width="2"/>`));
registerArt("temple:dodongos", svg(`
  <path d="M4 41V24C4 14 13 7 24 7s20 7 20 17v17z" fill="#8d6a52" stroke="#3e2a20" stroke-width="1.6"/>
  <path d="M12 41V29c0-6 5-10 12-10s12 4 12 10v12z" fill="#2a1814"/>
  <path d="m13 27 3 6 3-9 3 7h4l3-7 3 9 3-6M14 41l3-6 4 6M27 41l4-6 3 6" fill="#efe2c4" stroke="#efe2c4"/>
  <circle cx="15" cy="15" r="2.2" fill="#e8873c"/><circle cx="33" cy="15" r="2.2" fill="#e8873c"/>`));
registerArt("temple:jabujabu", svg(`
  <path d="M5 27c0-9 9-15 20-15 9 0 15 5 16 12l4-6v17l-5-4c-3 5-8 8-16 8C13 39 5 35 5 27z" fill="#6f9fb8" stroke="#28475a" stroke-width="1.6"/>
  <path d="M6 30c6 4 15 5 24 2" stroke="#f0d9d2" stroke-width="3"/>
  <circle cx="14" cy="22" r="2.2" fill="#1d2f3b"/>
  <path d="M22 12c-1-3-3-5-5-6M23 12c0-3 2-5 5-6" stroke="#a9e4ea" stroke-width="2"/>`));
registerArt("temple:forest", svg(`
  <path d="M4 40V24l5-9 5 9v16zM34 40V24l5-9 5 9v16z" fill="#47774a" stroke="#22402a" stroke-width="1.6"/>
  <path d="M13 40V19h22v21z" fill="#a39a7c" stroke="#45402f" stroke-width="1.6"/>
  <path d="m11 20 13-12 13 12z" fill="#6b5a7a" stroke="#352a42" stroke-width="1.6"/>
  <path d="M21 40v-8a3 3 0 0 1 6 0v8zM17 24h4v4h-4zM27 24h4v4h-4z" fill="#2b2733"/>`));
registerArt("temple:fire", svg(`
  <ellipse cx="24" cy="38" rx="18" ry="6" fill="#6b3527" stroke="#381711" stroke-width="1.6"/>
  <path d="M24 5c2 8 11 12 11 22 0 7-5 11-11 11s-11-4-11-11c0-6 4-8 5-13 3 2 4 4 4 7 3-4 3-10 2-16z" fill="#e2622e" stroke="#7a2415" stroke-width="1.6"/>
  <path d="M24 22c1 4 5 6 5 10 0 3-2 5-5 5s-5-2-5-5c0-4 4-6 5-10z" fill="#ffd36b"/>`));
registerArt("temple:water", svg(`
  <path d="M24 4c5 8 9 12 9 17a9 9 0 0 1-18 0c0-5 4-9 9-17z" fill="#5fb4d6" stroke="#1f5470" stroke-width="1.6"/>
  <path d="M19 21c0 3 2 5 4 5" stroke="#d9f4ff" stroke-width="2"/>
  <path d="M4 43v-4h6v-4h7v4h14v-4h7v4h6v4z" fill="#7f94a8" stroke="#33424f" stroke-width="1.6"/>
  <path d="M10 34h28" stroke="#a9e4ea" stroke-width="2.2"/>`));
registerArt("temple:shadow", svg(`
  <path d="M5 17c5-8 12-11 19-11s14 3 19 11c-5 8-12 11-19 11S10 25 5 17z" fill="#d8cfe4" stroke="#372c4b" stroke-width="1.6"/>
  <circle cx="24" cy="17" r="6.5" fill="#7a3550"/><circle cx="24" cy="17" r="2.6" fill="#1c1420"/>
  <path d="M24 28v5" stroke="#b34a5c" stroke-width="2.6"/>
  <path d="M8 36h32l-5 7H13z" fill="#6d5a4a" stroke="#2f241c" stroke-width="1.6"/>`));
registerArt("temple:spirit", svg(`
  <circle cx="24" cy="13" r="7" fill="#f0b843" stroke="#7a4f14" stroke-width="1.6"/>
  <path d="M24 2v2M13 6l2 2M35 6l-2 2M10 14h3M35 14h3" stroke="#f0b843" stroke-width="2"/>
  <path d="M5 42V30h7v-6h24v6h7v12z" fill="#c69a5e" stroke="#59401f" stroke-width="1.6"/>
  <path d="M20 42v-8h8v8zM8 34h4M36 34h4" fill="#3a2917" stroke="#59401f" stroke-width="1.6"/>`));
registerArt("temple:ganons", svg(`
  <path d="M6 43c2-7 7-10 18-10s16 3 18 10z" fill="#4b4358" stroke="#231d2d" stroke-width="1.6"/>
  <path d="M13 34V20h5v14zM30 34V20h5v14zM19 34V9h10v25z" fill="#7b728c" stroke="#2b2437" stroke-width="1.6"/>
  <path d="m12 20 3.5-6 3.5 6zM29 20l3.5-6 3.5 6zM18 9l6-7 6 7z" fill="#8f3a48" stroke="#3f1520" stroke-width="1.6"/>
  <path d="M22 18h4v5h-4zM22 28h4v6h-4z" fill="#ffcf6b"/>`));
