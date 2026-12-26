// The emblems of the games' dungeons on the welcome's cards: the editor's own drawings, in fixed colours that read on
// the plan's stage. The temples' (a tree over a pool, a snowy peak, waves, a tower with its reflection upside down; a
// hollow trunk, a cave of teeth, a whale, a house in the wood, a flame in a ring, a drop over steps, an eye over a
// boat, a sun over a shrine, a keep on a rock), then the smaller dungeons' (a clock among roots, a palace in petals, a
// door of leaves, a web, a flag over a fort, a wave and a thread, a tombstone under the moon, a well, a castle with a
// broken tower, a door behind a fall of water, a gate over rollers, a tree on the moon; a crown on a tomb, a bucket
// over an eye, a spade and a ghost's light, icicles round a flame, bars between two blades, a maze, a tower coming
// down).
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

registerArt("temple:opening", svg(`
  <path d="M5 43c1-8 5-12 5-20M43 43c-1-8-5-12-5-20M12 43c1-5 3-7 4-10M36 43c-1-5-3-7-4-10" stroke="#7a5a3c" stroke-width="3.4"/>
  <circle cx="24" cy="20" r="13.5" fill="#c9b183" stroke="#4a3b23" stroke-width="1.8"/>
  <circle cx="24" cy="20" r="9.5" fill="#f1e4c0"/>
  <path d="M24 20v-6M24 20l5 3" stroke="#4a3b23" stroke-width="2.2"/>
  <path d="M24 8.6v1.8M24 29.6v1.8M12.6 20h1.8M33.6 20h1.8" stroke="#4a3b23" stroke-width="1.8"/>`));
registerArt("temple:dekupalace", svg(`
  <path d="M24 5c5 5 7 10 6 16h-12c-1-6 1-11 6-16z" fill="#d9657f" stroke="#6b2338" stroke-width="1.6"/>
  <path d="M7 14c7 0 11 4 12 10H9c-2-3-3-6-2-10zM41 14c-7 0-11 4-12 10h10c2-3 3-6 2-10z" fill="#e58aa0" stroke="#6b2338" stroke-width="1.6"/>
  <path d="M10 24h28l-3 18H13z" fill="#8a6240" stroke="#3d2a1c" stroke-width="1.6"/>
  <path d="M20 42v-7a4 4 0 0 1 8 0v7z" fill="#2a1c14"/>
  <path d="M5 43c3-3 6-3 8 0M35 43c3-3 6-3 8 0" stroke="#5f9a56" stroke-width="3.2"/>`));
registerArt("temple:dekushrine", svg(`
  <path d="M24 5c10 4 15 12 15 22 0 7-3 12-6 16H15c-3-4-6-9-6-16C9 17 14 9 24 5z" fill="#4f8a4a" stroke="#24452a" stroke-width="1.6"/>
  <path d="M24 9v34M24 18l-9-3M24 18l9-3M24 27l-12-2M24 27l12-2" stroke="#9fd08b" stroke-width="1.8"/>
  <path d="M18 43V33a6 6 0 0 1 12 0v10z" fill="#23301f" stroke="#9fd08b" stroke-width="1.6"/>`));
registerArt("temple:swampspiders", svg(`
  <path d="M24 4v40M7 12l34 24M41 12 7 36" stroke="#cfc8dc" stroke-width="1.4"/>
  <path d="M24 10 13 16l-1 14 12 8 12-8-1-14zM24 17l-5 3-1 8 6 4 6-4-1-8z" stroke="#cfc8dc" stroke-width="1.4"/>
  <circle cx="24" cy="24" r="6.4" fill="#e0b13c" stroke="#5f4410" stroke-width="1.6"/>
  <circle cx="21.8" cy="23" r="1.4" fill="#33230a"/><circle cx="26.2" cy="23" r="1.4" fill="#33230a"/>
  <path d="M22 27h4" stroke="#33230a" stroke-width="1.6"/>`));
registerArt("temple:pirates", svg(`
  <path d="M5 43V27h7v-5h6v5h12v-5h6v5h7v16z" fill="#a58a68" stroke="#463524" stroke-width="1.6"/>
  <path d="M24 27V5" stroke="#463524" stroke-width="2.4"/>
  <path d="M25 6c6-2 9 3 15 0v11c-6 3-9-2-15 0z" fill="#7d3f8c" stroke="#3a1c43" stroke-width="1.6"/>
  <circle cx="32.5" cy="10.6" r="2.6" fill="#f3e8f5"/><path d="M29.5 15.2l6-1.6M29.5 13.6l6 1.6" stroke="#f3e8f5" stroke-width="1.5"/>
  <path d="M20 43v-7h8v7z" fill="#2b2018"/>
  <path d="M3 45c4-3 7-3 11 0s7 3 11 0 7-3 11 0 5 2 9 0" stroke="#7fd0dc" stroke-width="2.2"/>`));
registerArt("temple:oceanspiders", svg(`
  <path d="M24 3v13" stroke="#cfc8dc" stroke-width="1.6"/>
  <path d="M17 19c-4-1-6 0-8 3M17 23c-4 0-6 2-7 5M31 19c4-1 6 0 8 3M31 23c4 0 6 2 7 5" stroke="#e0b13c" stroke-width="2.2"/>
  <ellipse cx="24" cy="22" rx="7.4" ry="6.6" fill="#e0b13c" stroke="#5f4410" stroke-width="1.6"/>
  <circle cx="21.4" cy="21" r="1.4" fill="#33230a"/><circle cx="26.6" cy="21" r="1.4" fill="#33230a"/>
  <path d="M22 25h4" stroke="#33230a" stroke-width="1.6"/>
  <path d="M4 44V36c5-5 9-5 14 0s8 5 13 0 8-5 13 0v8z" fill="#2f7f97" stroke="#7fd0dc" stroke-width="1.8"/>`));
registerArt("temple:graveyard", svg(`
  <circle cx="35" cy="12" r="7" fill="#efe2b0"/><circle cx="38" cy="10" r="6" fill="#4a4566"/>
  <path d="M12 41V20a10 10 0 0 1 20 0v21z" fill="#8f94a8" stroke="#33364a" stroke-width="1.6"/>
  <path d="M22 17v11M18 21h8" stroke="#33364a" stroke-width="2.4"/>
  <path d="M4 42h40" stroke="#5f7f52" stroke-width="4"/>
  <path d="M36 41v-6c0-2 1-3 3-3" stroke="#5f7f52" stroke-width="2"/>`));
registerArt("temple:well", svg(`
  <path d="M9 17 24 6l15 11z" fill="#a0583c" stroke="#45210f" stroke-width="1.6"/>
  <path d="M13 17v13M35 17v13" stroke="#6b4a30" stroke-width="3"/>
  <path d="M24 17v11" stroke="#d9c9a0" stroke-width="1.6"/>
  <path d="M8 30h32l-3 13H11z" fill="#8f94a8" stroke="#33364a" stroke-width="1.6"/>
  <ellipse cx="24" cy="30" rx="16" ry="4.6" fill="#1f2333" stroke="#33364a" stroke-width="1.6"/>
  <path d="M12 37h24" stroke="#33364a" stroke-width="1.4"/>`));
registerArt("temple:ikanacastle", svg(`
  <path d="M5 42V14h4v3h3v-3h4v28z" fill="#a8895f" stroke="#443319" stroke-width="1.6"/>
  <path d="M32 42V22l3 2 2-4 3 3 3-1v20z" fill="#a8895f" stroke="#443319" stroke-width="1.6"/>
  <path d="M16 42V25h4v3h3v-3h3v3h3v-3h3v17z" fill="#c2a578" stroke="#443319" stroke-width="1.6"/>
  <path d="M20 42v-6a4 4 0 0 1 8 0v6z" fill="#2c2010"/>
  <path d="M9 21v4M38 29v4" stroke="#2c2010" stroke-width="2.4"/>
  <path d="m35 13 3-2M41 15l2-3M37 17l1 0" stroke="#a8895f" stroke-width="2.6"/>`));
registerArt("temple:secretshrine", svg(`
  <path d="M4 43V18C8 9 15 5 24 5s16 4 20 13v25z" fill="#6d6f80" stroke="#2b2d3a" stroke-width="1.6"/>
  <path d="M15 43V25a9 9 0 0 1 18 0v18z" fill="#1d2230"/>
  <path d="M24 21l1.8 4 4.2.4-3.2 2.8 1 4.2-3.8-2.2-3.8 2.2 1-4.2-3.2-2.8 4.2-.4z" fill="#ffd36b"/>
  <path d="M12 12v31M17 9v13M36 12v31M31 9v13" stroke="#8fd3ea" stroke-width="2.6"/>
  <path d="M6 44h36" stroke="#c9f0fa" stroke-width="2.4"/>`));
registerArt("temple:sakons", svg(`
  <path d="M4 34V15l9-8h22l9 8v19z" fill="#7d6a58" stroke="#33281e" stroke-width="1.6"/>
  <path d="M15 34V18h18v16z" fill="#241d17"/>
  <path d="M15 18h18v7H15z" fill="#c2a578" stroke="#33281e" stroke-width="1.6"/>
  <path d="M21 18v7M27 18v7" stroke="#33281e" stroke-width="1.6"/>
  <path d="M4 41h40" stroke="#4d5468" stroke-width="6"/>
  <circle cx="11" cy="41" r="4" fill="#a7aec2" stroke="#2b2d3a" stroke-width="1.5"/><circle cx="24" cy="41" r="4" fill="#a7aec2" stroke="#2b2d3a" stroke-width="1.5"/><circle cx="37" cy="41" r="4" fill="#a7aec2" stroke="#2b2d3a" stroke-width="1.5"/>`));
registerArt("temple:moon", svg(`
  <path d="M3 44c4-11 12-16 21-16s17 5 21 16z" fill="#d8cfa6" stroke="#6b6240" stroke-width="1.6"/>
  <circle cx="13" cy="39" r="2.4" fill="#b9ae80"/><circle cx="34" cy="37" r="3" fill="#b9ae80"/><circle cx="26" cy="41" r="1.6" fill="#b9ae80"/>
  <path d="M23 29c.6-4 .6-7 0-10h3c-.6 3-.6 6 0 10z" fill="#8a6240" stroke="#3d2a1c" stroke-width="1.4"/>
  <path d="M24.500 4c6 0 10.500 3.600 10.500 8.200S30 19.400 24.500 19.400 14 16.800 14 12.200 18.500 4 24.500 4z" fill="#5f9a56" stroke="#24452a" stroke-width="1.6"/>
  <path d="M6 8v3M4.500 9.500h3M41 17v3M39.500 18.500h3" stroke="#efe9ff" stroke-width="1.5"/>`));
registerArt("temple:royaltomb", svg(`
  <path d="M8 42V27h32v15z" fill="#8f94a8" stroke="#33364a" stroke-width="1.6"/>
  <path d="M5 27h38l-4-6H9z" fill="#b3b8c9" stroke="#33364a" stroke-width="1.6"/>
  <path d="M15 18V7l4.500 5L24 5l4.500 7L33 7v11z" fill="#e8bf4a" stroke="#6b4d0f" stroke-width="1.6"/>
  <circle cx="24" cy="14" r="1.8" fill="#b34a5c"/>
  <path d="M15 34h18" stroke="#33364a" stroke-width="1.8"/>`));
registerArt("temple:bottomwell", svg(`
  <path d="M6 4h36v14H6z" fill="#8f94a8" stroke="#33364a" stroke-width="1.6"/>
  <path d="M6 11h36M18 4v7M30 4v7M12 11v7M24 11v7M36 11v7" stroke="#33364a" stroke-width="1.3"/>
  <path d="M10 18h28v26H10z" fill="#1c1a2a"/>
  <path d="M24 4v17" stroke="#d9c9a0" stroke-width="1.8"/>
  <path d="M18 21h12l-1.600 8h-8.800z" fill="#a0713c" stroke="#45290f" stroke-width="1.5"/>
  <path d="M13 38c3-4 7-5.500 11-5.500S32 34 35 38c-3 4-7 5.500-11 5.500S16 42 13 38z" fill="#d8cfe4"/>
  <circle cx="24" cy="38" r="3.400" fill="#b34a5c"/><circle cx="24" cy="38" r="1.300" fill="#1c1420"/>`));
registerArt("temple:dampesgrave", svg(`
  <path d="M3 43c4-8 10-11 17-11s13 3 17 11z" fill="#6b5138" stroke="#33241a" stroke-width="1.600"/>
  <path d="M14 33 27 9" stroke="#a0713c" stroke-width="3"/>
  <path d="m24 8 7 4" stroke="#a0713c" stroke-width="3"/>
  <path d="M10 32c1-4 3-5 6-3l3 2c-1 5-4 8-8 9-2-2-2-5-1-8z" fill="#a7aec2" stroke="#33364a" stroke-width="1.500"/>
  <path d="M37 13c1 4 6 6 6 12a6.500 6.500 0 0 1-13 0c0-4 2-5 3-8 2 1 2.500 2 2.500 3.500C37.500 18.500 38 16 37 13z" fill="#7ad0e8" stroke="#2a6b80" stroke-width="1.600"/>
  <path d="M36.500 23c.6 2 2.500 2.600 2.500 4.600a2.500 2.500 0 0 1-5 0c0-2 1.900-2.600 2.500-4.600z" fill="#eafaff"/>`));
registerArt("temple:icecavern", svg(`
  <path d="M4 42V20C7 11 15 6 24 6s17 5 20 14v22z" fill="#5d86ad" stroke="#24405c" stroke-width="1.600"/>
  <path d="M11 42V25c2-6 7-9 13-9s11 3 13 9v17z" fill="#16283b"/>
  <path d="m12 22 2.500 9L17 18.500l3 10 3-12 3 12 3-10 2.500 12.500L34 22" fill="#dff3ff" stroke="#8fc6e8" stroke-width="1.200"/>
  <path d="M24 28c1 4 5 5 5 9.500a5 5 0 0 1-10 0C19 33 23 32 24 28z" fill="#4fa8f0" stroke="#d5efff" stroke-width="1.500"/>`));
registerArt("temple:hideout", svg(`
  <path d="M5 43V18h38v25z" fill="#c08d5c" stroke="#4d3017" stroke-width="1.600"/>
  <path d="M3 18h42l-4-6H7z" fill="#d9ad7c" stroke="#4d3017" stroke-width="1.600"/>
  <path d="M15 43V27h18v16z" fill="#2a1a0f"/>
  <path d="M19 27v16M24 27v16M29 27v16" stroke="#a7aec2" stroke-width="2"/>
  <path d="M8 24c5 1 7 6 6 12M40 24c-5 1-7 6-6 12" stroke="#eef1f8" stroke-width="2.800"/>
  <path d="M7.500 23l-2-2M40.500 23l2-2" stroke="#b34a5c" stroke-width="3"/>`));
registerArt("temple:gerudotraining", svg(`
  <path d="M5 5h38v38H5z" fill="#c08d5c" stroke="#4d3017" stroke-width="1.800"/>
  <path d="M11 43V11h26v26H17V17h14v14h-8v-8" stroke="#4d3017" stroke-width="3"/>
  <circle cx="26" cy="25.500" r="2.400" fill="#ffd36b" stroke="#6b4d0f" stroke-width="1.200"/>`));
registerArt("temple:escape", svg(`
  <path d="m14 42-3-26 4-.5.4 3 3.500-.4-.4-3 4-.5.4 3 3.500-.4-.4-3 4-.5L35 40z" fill="#6f667f" stroke="#2b2536" stroke-width="1.600"/>
  <path d="m21 41-.8-6c-.4-5 6.600-6 7.400-1l.8 6z" fill="#e8873c"/>
  <path d="M38 8l4 1-1 4-4-1zM35 20l5 1-2 5-4-2zM41 29l3 2-2 3-3-1z" fill="#8d84a0" stroke="#2b2536" stroke-width="1.300"/>
  <path d="M39 4v2M41 16v2" stroke="#8d84a0" stroke-width="1.500"/>
  <path d="M5 43h38" stroke="#b34a2c" stroke-width="3"/>
  <path d="M9 11 7 7M14 9l0-4M5 17l-3-2" stroke="#e8873c" stroke-width="1.800"/>`));
