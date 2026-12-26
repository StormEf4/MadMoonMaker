// The boss's pictures for simple mode (src/ui/art.js): its looks as simple symbols (a flame, a mask and a sword, a
// frog, a snowflake, a lizard, a cloaked figure, a wolf: never a likeness of the game's own), its attacks as small
// diagrams of what each does (attack:charge, slam, volley...), how hard it is, what its fight refuses, what
// it leaves when it's beaten, and the palette's Boss category. Drawn here on a 48 by 48 grid.
import { registerArt } from "../ui/art.js";
import { svg } from "../people/art.js";

const INK = "#1d2330";

export const BOSS_ART = {
  flame: svg(`<path d="M24 44c-9 0-15-6-15-14 0-9 7-13 8-22 4 3 6 7 6 11 2-2 3-5 3-9 7 5 13 12 13 20 0 8-6 14-15 14z"
    fill="#ff8a3d"/><path d="M24 44c-4 0-7-3-7-7 0-4 3-6 4-10 2 2 3 4 3 6 1-1 2-2 2-4 3 2 5 5 5 8 0 4-3 7-7 7z"
    fill="#ffd84a"/>`),
  odolwa: svg(`<path d="M9 43 39 9" fill="none" stroke-width="4"/><path d="M36 6l6 6-4 1-3-3z" fill="#c9d2df"/>
    <path d="M12 12h24v14c0 9-6 15-12 15S12 35 12 26z" fill="#e0a868"/>
    <path d="M17 21l5 2M31 21l-5 2" fill="none" stroke-width="3"/><path d="M19 32h10" fill="none" stroke-width="3"/>
    <path d="M12 12 8 6M24 12V4M36 12l4-6" fill="none" stroke="#e05555" stroke-width="3"/>`),
  gekko: svg(`<path d="M6 30c0-10 8-16 18-16s18 6 18 16c0 7-8 12-18 12S6 37 6 30z" fill="#6fcf5a"/>
    <circle cx="14" cy="14" r="7" fill="#6fcf5a"/><circle cx="34" cy="14" r="7" fill="#6fcf5a"/>
    <circle cx="14" cy="14" r="3" fill="${INK}"/><circle cx="34" cy="14" r="3" fill="${INK}"/>
    <path d="M14 32c6 5 14 5 20 0" fill="none"/>`),
  eeno: svg(`<g stroke="#2a78c8" stroke-width="4"><path d="M24 4v40M7 14l34 20M7 34l34-20"/>
    <path d="M18 6l6 5 6-5M18 42l6-5 6 5M4 21l8 2-2 8M44 27l-8-2 2-8M4 27l8-2-2-8M44 21l-8 2 2 8" fill="none"/></g>
    <circle cx="24" cy="24" r="5" fill="#dff1ff"/>`),
  dinolfos: svg(`<path d="M24 6c4 0 6 3 6 7l-1 6c3 3 4 7 3 12-1 4-4 6-8 6s-7-2-8-6c-1-5 0-9 3-12l-1-6c0-4 2-7 6-7z"
    fill="#5cc46b"/><path d="M24 37c0 4 3 6 8 7" fill="none" stroke-width="3"/>
    <path d="M19 20l-8-4M29 20l8-4M18 31l-8 4M30 31l8 4" fill="none" stroke-width="3"/>
    <circle cx="21" cy="11" r="1.4" fill="${INK}"/><circle cx="27" cy="11" r="1.4" fill="${INK}"/>`),
  garo_master: svg(`<path d="M24 4c9 0 14 8 14 18v22H10V22C10 12 15 4 24 4z" fill="#6a4ca8"/>
    <path d="M16 18c0-5 4-8 8-8s8 3 8 8v6H16z" fill="#241a3a"/>
    <path d="M19 19l4 1M29 19l-4 1" fill="none" stroke="#ffd84a" stroke-width="2.5"/>
    <path d="M17 44l3-12 4 6 4-6 3 12" fill="#4a347a"/>`),
  white_wolfos: svg(`<path d="M8 6l9 10h14l9-10-2 18c0 10-6 18-14 18S10 34 10 24z" fill="#e8edf5"/>
    <path d="M18 35c2 2 4 3 6 3s4-1 6-3l-6-5z" fill="#c9d2df"/><circle cx="24" cy="31" r="2" fill="${INK}"/>
    <path d="M16 24l5 2M32 24l-5 2" fill="none" stroke-width="3"/>`),
};

// Its looks in words, for simple mode: [its key, its word, a tip]
export const BOSS_LOOK_WORDS = [
  ["flame", "Flame", "A living flame: the lightest look, quick to load"],
  ["odolwa", "Masked warrior", "A masked jungle warrior with a great sword"],
  ["gekko", "Frog", "A big-eyed frog who fights dirty"],
  ["eeno", "Snowman", "A creature of the snowy slopes"],
  ["dinolfos", "Lizard", "A fire-breathing lizard warrior"],
  ["garo_master", "Cloaked master", "A hooded fighter from the shadows"],
  ["white_wolfos", "Snow wolf", "A white wolf, quick to pounce"],
];
for (const [look, picture] of Object.entries(BOSS_ART)) registerArt("boss:" + look, picture);

// -------------------------------------------------------------------------------- attacks, each as what it does
// (the boss a dark round body on the left, Link a small green figure where he stands)
const LINK = (x, y) => `<path d="M${x} ${y}l-3 7h6z" fill="#4fbf5a" stroke-width="1.8"/><circle cx="${x}" cy="${y - 2}"
  r="2.4" fill="#ffd08a" stroke-width="1.6"/>`;
export const ATTACK_ART = {
  charge: svg(`<path d="M4 40h40" fill="none" stroke="#8a97ab" stroke-width="2"/>
    <circle cx="15" cy="29" r="9" fill="#7a5cc8"/><path d="M2 25h4M1 30h4M2 35h4" fill="none" stroke-width="2"/>
    <path d="M26 29h10M32 24l5 5-5 5" fill="none" stroke="#e05555" stroke-width="3.5"/>${LINK(42, 32)}`),
  slam: svg(`<path d="M2 41h44" fill="none" stroke="#8a97ab" stroke-width="2"/>
    <path d="M8 30C10 12 26 8 28 22" fill="none" stroke="#e05555" stroke-width="2.5" stroke-dasharray="3 3"/>
    <circle cx="28" cy="15" r="8" fill="#7a5cc8"/>
    <ellipse cx="28" cy="40" rx="8" ry="2.5" fill="none" stroke="#e05555" stroke-width="2.5"/>
    <ellipse cx="28" cy="40" rx="16" ry="5" fill="none" stroke="#ff9a7a" stroke-width="2"/>`),
  volley: svg(`<circle cx="11" cy="24" r="8" fill="#7a5cc8"/>
    <g fill="#ffb02e"><circle cx="26" cy="14" r="3.2"/><circle cx="31" cy="25" r="3.2"/><circle cx="26" cy="36" r="3.2"/>
    </g><path d="M19 17l3-1M22 25h4M19 33l3 1" fill="none" stroke="#e05555" stroke-width="2"/>${LINK(42, 26)}`),
  summon: svg(`<circle cx="24" cy="26" r="8" fill="#7a5cc8"/>
    <g fill="#e05555"><path d="M8 8l4 4-4 4-4-4z"/><path d="M40 8l4 4-4 4-4-4z"/><path d="M8 34l4 4-4 4-4-4z"/>
    <path d="M40 34l4 4-4 4-4-4z"/></g>
    <path d="M24 6v6M24 40v4M14 26H9M39 26h-5" fill="none" stroke="#ffb02e" stroke-width="2.5"/>`),
  grab: svg(`<path d="M5 30c4-12 12-16 22-14" fill="none" stroke="#7a5cc8" stroke-width="6"/>
    <path d="M24 9c2-3 6-3 7 0l1 5 2-4c2-2 5-1 5 2l-2 8 3-3c2-1 4 1 3 3l-6 9c-3 4-8 5-12 3l-5-4z" fill="#9a7ce8"/>
    ${LINK(34, 34)}<path d="M28 41h12" fill="none" stroke="#e05555" stroke-width="2.5"/>`),
  swipe: svg(`<circle cx="15" cy="27" r="9" fill="#7a5cc8"/><path d="M22 8C36 10 40 26 30 40C32 28 30 16 22 8z"
    fill="#c9d2df" stroke="#e05555" stroke-width="2.5"/>${LINK(42, 30)}`),
  spin: svg(`<circle cx="24" cy="24" r="8" fill="#7a5cc8"/><path d="M6 24a18 18 0 0 1 31-12M42 24a18 18 0 0 1-31 12"
    fill="none" stroke="#e05555" stroke-width="3.5"/><path d="M38 5v8h-8M10 43v-8h8" fill="none" stroke="#e05555"
    stroke-width="3"/>`),
  beam: svg(`<circle cx="11" cy="16" r="8" fill="#7a5cc8"/><path d="M18 18 46 34l-3 7L15 24z" fill="#ffd84a"
    stroke="#e05555" stroke-width="2"/><path d="M4 42h40" fill="none" stroke="#8a97ab" stroke-width="2"/>`),
  breath: svg(`<circle cx="10" cy="22" r="8" fill="#7a5cc8"/><path d="M18 22C26 12 34 10 45 10C42 16 45 19 42 23C45 27
    42 31 45 36C34 35 26 32 18 24z" fill="#ff8a3d"/><path d="M22 23C29 18 34 18 39 19C36 23 38 26 36 28C31 29 27 27 22 23z"
    fill="#ffd84a" stroke="none"/>`),
  rain: svg(`<g fill="#b98a5a"><path d="M8 8l7-3 5 5-3 7-7-1z"/><path d="M27 4l6-1 4 5-3 5-6-1z"/><path d="M34 20l6-2 4
    5-3 5-6-1z"/></g><path d="M11 20v6M31 16v8M39 31v4" fill="none" stroke="#e05555" stroke-width="2.5"/>
    ${LINK(22, 34)}<path d="M4 44h40" fill="none" stroke="#8a97ab" stroke-width="2"/>`),
  burrow: svg(`<path d="M2 28h12M34 28h12" fill="none" stroke="#8a97ab" stroke-width="2.5"/><path d="M12 30C14 40 34 40 36
    30L40 44H8z" fill="#b98a5a"/><path d="M16 30a8 8 0 0 1 16 0v8H16z" fill="#7a5cc8"/><path d="M24 18V6M19 10l5-5 5 5"
    fill="none" stroke="#e05555" stroke-width="3"/>`),
  orbs: svg(`<circle cx="10" cy="24" r="8" fill="#7a5cc8"/><circle cx="29" cy="15" r="6" fill="#ffd84a"/>
    <path d="M20 13c-3 1-4 3-5 5" fill="none" stroke-width="2"/>${LINK(40, 32)}<path d="M36 24C32 32 24 36 18 34M21 30l-4
    4 5 3" fill="none" stroke="#e05555" stroke-width="2.5"/>`),
  vanish: svg(`<circle cx="13" cy="30" r="9" fill="none" stroke-dasharray="3 3" stroke-width="2"/><circle cx="35" cy="18"
    r="9" fill="#7a5cc8"/><path d="M18 14c2-4 5-6 8-7M22 38c4 0 8-2 10-6" fill="none" stroke="#ffb02e"
    stroke-width="2.5"/>`),
  rest: svg(`<circle cx="20" cy="30" r="11" fill="#7a5cc8"/><path d="M14 29l5 2M27 29l-4 2" fill="none"
    stroke-width="2.5"/><path d="M30 14h7l-7 8h7M39 4h5l-5 6h5" fill="none" stroke="#3fa9f5" stroke-width="2.5"/>`),
};
export const ATTACK_WORDS = {
  charge: ["Charge", "Runs at Link across the floor"],
  slam: ["Slam", "Leaps onto Link and shakes the ground where it lands"],
  volley: ["Volley", "Shoots a few shots at Link"],
  summon: ["Summon", "Calls up enemies round it"],
  grab: ["Grab", "Grabs Link and throws him, unless he wriggles free"],
  swipe: ["Strike", "Strikes in front of it"],
  spin: ["Spin", "Spins after Link"],
  beam: ["Beam", "A beam that turns after Link"],
  breath: ["Breath", "Breathes fire, ice or worse"],
  rain: ["Falling rocks", "Rocks fall round Link"],
  burrow: ["Dig", "Digs under, and comes up beneath Link"],
  orbs: ["Magic ball", "Balls that follow Link: he can strike them back"],
  vanish: ["Vanish", "Vanishes, and comes back near Link"],
  rest: ["Rest", "Rests: a moment to strike it"],
};
for (const [kind, picture] of Object.entries(ATTACK_ART)) registerArt("attack:" + kind, picture);

// ------------------------------------------------------------------------------------------------ the fight's rest
registerArt("cat:boss", svg(`<path d="M6 38 4 12l11 10 9-14 9 14 11-10-2 26z" fill="#ffd84a"/>
  <path d="M6 38h36v5H6z" fill="#e0a868"/><circle cx="24" cy="28" r="3" fill="#e05555"/>`));
const bars = (n) => svg([0, 1, 2].map((i) => `<rect x="${7 + i * 13}" y="${30 - i * 9}" width="9"
  height="${12 + i * 9}" rx="2" fill="${i < n ? ["#6fdc7a", "#ffb02e", "#e05555"][n - 1] : "#d6dae1"}"/>`).join(""));
registerArt("boss:easy", bars(1));
registerArt("boss:normal", bars(2));
registerArt("boss:hard", bars(3));
// its own numbers, none of the three: bars of its own height, and a pencil
registerArt("boss:custom", svg([0, 1, 2].map((i) => `<rect x="${5 + i * 11}" y="${[24, 30, 18][i]}" width="8"
  height="${[18, 12, 24][i]}" rx="2" fill="#9aa6c4"/>`).join("") + `<path d="M30 30L42 9L46 11.5L34 32.5L29.5 34Z"
  fill="#ffd23f"/><path d="M42 9L46 11.5" stroke-width="3"/>`));
registerArt("boss:angry", svg(`<circle cx="24" cy="26" r="16" fill="#ff8a3d"/>
  <path d="M15 20l7 3M33 20l-7 3" fill="none" stroke-width="3"/><path d="M17 34c4-3 10-3 14 0" fill="none"
  stroke-width="3"/><path d="M33 4v6M38 6l-3 5M43 11l-5 2" fill="none" stroke="#e05555" stroke-width="3"/>`));
const NO = `<path d="M8 8l32 32" fill="none" stroke="#e05555" stroke-width="5"/>`;
registerArt("refuse:heal", svg(`<path d="M24 41S6 30 6 17a9 9 0 0 1 18-3 9 9 0 0 1 18 3c0 13-18 24-18 24z"
  fill="#ff6b7d"/>${NO}`));
registerArt("refuse:magic", svg(`<path d="M18 6h12v6l7 10v16a4 4 0 0 1-4 4H15a4 4 0 0 1-4-4V22l7-10z"
  fill="#6fdc7a"/><path d="M16 6h16" fill="none" stroke-width="3"/>${NO}`));
registerArt("refuse:masks", svg(`<path d="M7 12c10-5 24-5 34 0 0 16-8 28-17 28S7 28 7 12z" fill="#ffe68a"/>
  <path d="M14 21l6 1M34 21l-6 1M19 31c3 2 7 2 10 0" fill="none" stroke-width="3"/>${NO}`));
registerArt("refuse:explosives", svg(`<circle cx="22" cy="28" r="14" fill="#4a5a78"/>
  <path d="M31 17l5-5" fill="none" stroke-width="4"/><path d="M37 11l3-3M38 4v3M44 10h-3" fill="none"
  stroke="#ffb02e" stroke-width="2.5"/>${NO}`));
registerArt("reward:heart", svg(`<path d="M8 10h32v30H8z" fill="#d8f0ff" stroke="#3fa9f5"/>
  <path d="M24 36S12 29 12 20a6 6 0 0 1 12-2 6 6 0 0 1 12 2c0 9-12 16-12 16z" fill="#ff6b7d"/>`));
registerArt("reward:warp", svg(`<ellipse cx="24" cy="38" rx="17" ry="6" fill="#7fc4ff"/>
  <path d="M10 37c-1-12 3-28 14-31 11 3 15 19 14 31" fill="#bfe3ff" stroke="#3fa9f5"/>
  <path d="M19 30c2-6 2-12 5-18M29 30c-2-6-2-12-5-18" fill="none" stroke="#ffffff" stroke-width="2"/>`));
registerArt("music:fight", svg(`<path d="M18 36V10l20-4v26" fill="none" stroke-width="3.5"/>
  <ellipse cx="13" cy="36" rx="6" ry="5" fill="#ff8a3d"/><ellipse cx="33" cy="32" rx="6" ry="5" fill="#ff8a3d"/>`));
registerArt("music:big", svg(`<path d="M18 36V10l20-4v26" fill="none" stroke-width="3.5"/>
  <ellipse cx="13" cy="36" rx="6" ry="5" fill="#e05555"/><ellipse cx="33" cy="32" rx="6" ry="5" fill="#e05555"/>
  <path d="M4 8l4 4M44 40l-4-4M6 22H2" fill="none" stroke="#e05555" stroke-width="2.5"/>`));
registerArt("music:room", svg(`<path d="M18 36V10l20-4v26" fill="none" stroke-width="3.5"/>
  <ellipse cx="13" cy="36" rx="6" ry="5" fill="#8fd3ff"/><ellipse cx="33" cy="32" rx="6" ry="5" fill="#8fd3ff"/>`));
registerArt("music:other", svg(`<path d="M18 36V10l20-4v26" fill="none" stroke-width="3.5"/>
  <ellipse cx="13" cy="36" rx="6" ry="5" fill="#b591e8"/><ellipse cx="33" cy="32" rx="6" ry="5" fill="#b591e8"/>`));

// ------------------------------------------------------------------------------------------ the creatures' choices
registerArt("cat:creatures", svg(`<path d="M8 20 5 7l11 6c5-2 11-2 16 0l11-6-3 13c4 12-3 22-16 22S4 32 8 20z"
  fill="#6fbf73"/><path d="M14 23l6 3M34 23l-6 3M17 34l3-2 4 3 4-3 3 2" fill="none"/><path d="M30 44 46 28M41 28l5 5"
  fill="none" stroke="#c9d2df" stroke-width="4"/>`));
const shield = (body) => svg(`<path d="M24 5 40 10v13c0 10-7 17-16 20C15 40 8 33 8 23V10z" fill="#8fb3d9"/>${body}`);
registerArt("armour:none", svg(`<path d="M10 40 34 10M30 6l9 9" fill="none" stroke="#c9d2df" stroke-width="5"/>
  <path d="M8 36l7 7" fill="none" stroke-width="4"/><path d="M36 26l3 5 5 1-4 4 1 6-5-3-5 3 1-6-4-4 5-1z"
  fill="#ffd84a"/>`));
registerArt("armour:opening", shield(`<circle cx="24" cy="23" r="10" fill="#ffffff"/><path d="M24 17v6l4 3" fill="none"
  stroke-width="2.5"/>`));
registerArt("armour:down", svg(`<ellipse cx="24" cy="36" rx="17" ry="7" fill="#7a5cc8"/><path d="M16 34l5 3M32 34l-5 3"
  fill="none" stroke-width="2.5"/><g fill="#ffd84a" stroke-width="1.5"><path d="M12 14l2 4 4 1-3 3v4l-3-2-4 2 1-4-3-3
  4-1z"/><path d="M35 8l2 4 4 1-3 3v4l-3-2-4 2 1-4-3-3 4-1z"/></g>`));
registerArt("armour:front", shield(`<path d="M24 12v22M15 21h18" fill="none" stroke="#ffd84a" stroke-width="4"/>`));
const pips = (n) => svg(Array.from({ length: 4 }, (_, i) => `<path d="M${12 + (i % 2) * 24} ${23 + (i > 1 ? 21 : 0)}s-9-6-9-12a5
  5 0 0 1 9-3 5 5 0 0 1 9 3c0 6-9 12-9 12z" fill="${i < n ? "#ff6b7d" : "#d6dae1"}"/>`).join(""));
["weak", "normal", "tough", "mighty"].forEach((k, i) => registerArt("tough:" + k, pips(i + 1)));
["small", "normal", "big", "huge"].forEach((k, i) => {
  const r = [5, 9, 13, 18][i];
  registerArt("size:" + k, svg(`<path d="M4 44h40" fill="none" stroke="#8a97ab" stroke-width="2"/><circle cx="24"
    cy="${44 - r}" r="${r}" fill="#6fbf73"/>`));
});
registerArt("idle:stand", svg(`<path d="M6 42h36" fill="none" stroke="#8a97ab" stroke-width="2.5"/><circle cx="24" cy="28"
  r="12" fill="#6fbf73"/><path d="M18 27h4M26 27h4" fill="none"/>`));
registerArt("idle:wander", svg(`<circle cx="32" cy="16" r="9" fill="#6fbf73"/><path d="M5 40c6-8 10 2 15-5s6-6 9-8"
  fill="none" stroke="#e05555" stroke-width="3" stroke-dasharray="4 4"/>`));
registerArt("idle:buried", svg(`<path d="M4 30h40v14H4z" fill="#b98a5a"/><path d="M15 30a9 9 0 0 1 18 0z"
  fill="#6fbf73"/><path d="M20 27h2M26 27h2" fill="none"/>`));
registerArt("idle:patrol", svg(`<path d="M8 40H40V24" fill="none" stroke="#e05555" stroke-width="3" stroke-dasharray="4 4"/>
  <circle cx="8" cy="40" r="4" fill="#ffd34d"/><circle cx="40" cy="40" r="4" fill="#ffd34d"/><circle cx="36" cy="16"
  r="9" fill="#6fbf73"/><path d="M32 15h2M38 15h2" fill="none"/>`));
const goes = (path) => svg(`<circle cx="12" cy="24" r="8" fill="#6fbf73"/>${LINK(39, 22)}<path d="${path}" fill="none"
  stroke="#e05555" stroke-width="3"/>`);
registerArt("move:chase", goes("M22 24h9M27 19l5 5-5 5"));
registerArt("move:circle", goes("M16 12C26 2 46 6 46 20M41 17l5 4 3-6M14 36c8 8 24 8 30 0"));
registerArt("move:keep", goes("M22 24h8M22 17v14M31 17v14"));
registerArt("move:flee", goes("M31 24h-9M26 19l-5 5 5 5"));
registerArt("move:stay", goes("M5 36h14M12 33v8"));
registerArt("move:hops", svg(`<path d="M4 42h40" fill="none" stroke="#8a97ab" stroke-width="2.5"/><path d="M6 38c2-16 12-16
  14 0 2-20 14-20 16 0" fill="none" stroke="#e05555" stroke-width="2.5" stroke-dasharray="4 3"/><circle cx="38" cy="26"
  r="8" fill="#6fbf73"/>`));
