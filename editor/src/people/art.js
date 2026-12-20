// The people's pictures for simple mode (EASY.md, "Shared pieces": src/ui/art.js): a person's look as a simple symbol
// of what they are (a hammer for the carpenter, an apron, a pinwheel for a child...), never a likeness of the game's
// people; a conversation's steps (talk:says, talk:asks, talk:gives, talk:takes, talk:only-if, talk:remembers...); the
// palette's People category. All drawn here, on a 48 by 48 grid: bold fills that read on light and dark panels, and a
// dark outline.
import { registerArt } from "../ui/art.js";

const INK = "#1d2330";
// A picture: its shapes in one <svg>, outlined in the ink unless a shape says otherwise
export const svg = (body) => `<svg viewBox="0 0 48 48" xmlns="http://www.w3.org/2000/svg" stroke="${INK}"
  stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round">${body}</svg>`;

// ------------------------------------------------------------------------------------------------- people's looks
export const LOOK_ART = {
  // a carpenter: a hammer
  man: svg(`<path d="M27 21 11 37a3 3 0 0 0 4 4l16-16z" fill="#c98a4b"/>
    <path d="M21 9h14l6 6v6l-5 2-3-3-6 6-4-4 6-6-8-4z" fill="#9aa4b4"/>`),
  // a woman: an apron with its pocket and ties
  woman: svg(`<path d="M17 10c0-7 14-7 14 0" fill="none"/><path d="M17 10h14v10l5 22H12l5-22z" fill="#ef8fb0"/>
    <path d="M17 20h14M17 20h-6l-3-3M11 20l-3 3M31 20h6l3-3M37 20l3 3" fill="none"/>
    <path d="M19 27h10v6a3 3 0 0 1-3 3h-4a3 3 0 0 1-3-3z" fill="#fff4f7"/>`),
  // a child: a pinwheel on its stick
  child: svg(`<path d="M24 24v20" fill="none" stroke-width="3"/>
    <path d="M24 24 24 6a9 9 0 0 1 9 9z" fill="#ffcf3f"/><path d="M24 24h18a9 9 0 0 1-9 9z" fill="#4fb4ff"/>
    <path d="M24 24v18a9 9 0 0 1-9-9z" fill="#ff6b6b"/>
    <path d="M24 24H6a9 9 0 0 1 9-9z" fill="#6fdc7a"/><circle cx="24" cy="24" r="2.5" fill="${INK}"/>`),
  // an old woman: a ball of wool and its needles
  old_woman: svg(`<path d="M12 40 34 8M20 42 40 14" fill="none" stroke-width="3"/>
    <circle cx="22" cy="28" r="13" fill="#b591e8"/>
    <path d="M12 22c6 2 14 8 18 17M14 33c4-6 12-12 21-12M22 15c-2 6-2 18 2 26" fill="none" stroke-width="2"/>`),
  // a Goron: a round rock with its cracks
  goron: svg(`<path d="M8 34c-2-10 4-22 16-24 12-1 19 8 18 19-1 9-7 13-17 13S10 40 8 34z" fill="#b08d6a"/>
    <path d="M20 14l3 7-5 4M31 24l5 3-2 6M16 33l6-2 3 5" fill="none" stroke-width="2"/>`),
  // a Zora: a fish of the bay
  zora: svg(`<path d="M5 24c8-11 22-13 32-4l6-6v20l-6-6c-10 9-24 7-32-4z" fill="#3fa9f5"/>
    <path d="M20 14c2-4 7-6 11-5l-3 6" fill="#8fd3ff"/><circle cx="14" cy="22" r="2.5" fill="${INK}"/>
    <path d="M24 30c3 1 6 0 8-2" fill="none" stroke-width="2"/>`),
  // a business scrub: a big leaf on its stem
  deku: svg(`<path d="M24 44V28" fill="none" stroke-width="3"/>
    <path d="M24 30C10 30 6 16 10 6c10 0 22 4 22 16 0 5-3 8-8 8z" fill="#5cc46b"/>
    <path d="M24 30C21 22 17 15 11 8" fill="none" stroke-width="2"/>`),
  // a scholar: an open book
  scholar: svg(`<path d="M24 13c-5-4-12-4-18-2v26c6-2 13-2 18 2z" fill="#f4e7c8"/>
    <path d="M24 13c5-4 12-4 18-2v26c-6-2-13-2-18 2z" fill="#e9d6a8"/>
    <path d="M10 18c3-1 7-1 10 1M10 24c3-1 7-1 10 1M28 19c3-2 7-2 10-1M28 25c3-2 7-2 10-1" fill="none"
      stroke-width="2"/>`),
};

// A person's look in words, for simple mode: [its key, its word, a tip of what it is]
export const LOOK_WORDS = [
  ["man", "Carpenter", "A builder in work clothes"],
  ["woman", "Woman", "A woman of the town, in her apron"],
  ["child", "Child", "A child of the town"],
  ["old_woman", "Old woman", "A grandmother of the town"],
  ["goron", "Goron", "One of the rock people of the mountain"],
  ["zora", "Zora", "One of the fish people of the bay"],
  ["deku", "Scrub", "A small leafy trader who sells from his flower"],
  ["scholar", "Scholar", "A learned person who studies the sea"],
];
export const lookWord = (look) => (LOOK_WORDS.find(([k]) => k === (look || "man")) || LOOK_WORDS[0]);

for (const [look, picture] of Object.entries(LOOK_ART)) registerArt("look:" + look, picture);

// A person with no look of their own (the palette's category)
registerArt("cat:people", svg(`<circle cx="24" cy="15" r="8" fill="#ffd08a"/>
  <path d="M9 42c0-10 7-16 15-16s15 6 15 16z" fill="#4fb4ff"/>`));
registerArt("sign", svg(`<path d="M24 26v18" fill="none" stroke-width="4"/>
  <path d="M7 9h34v17H7z" fill="#c98a4b"/><path d="M12 15h24M12 20h16" fill="none" stroke-width="2"/>`));

// ----------------------------------------------------------------------------------------- a conversation's steps
const BUBBLE = "M7 9h34a4 4 0 0 1 4 4v16a4 4 0 0 1-4 4H22l-9 8v-8H7a4 4 0 0 1-4-4V13a4 4 0 0 1 4-4z";
registerArt("talk:says", svg(`<path d="${BUBBLE}" fill="#ffffff"/>
  <path d="M11 17h26M11 24h18" fill="none" stroke-width="2.5"/>`));
registerArt("talk:asks", svg(`<path d="${BUBBLE}" fill="#ffe68a"/>
  <path d="M19 16a5 5 0 1 1 6 5c-1 1-1 2-1 3" fill="none" stroke-width="3"/><circle cx="24" cy="28.5" r="1.2"
  fill="${INK}"/>`));
registerArt("talk:gives", svg(`<path d="M8 20h32v22H8z" fill="#ff7a8a"/><path d="M5 14h38v8H5z" fill="#ff9aa6"/>
  <path d="M21 14h6v28h-6z" fill="#ffd84a"/>
  <path d="M24 14c-4-6-10-8-11-4s6 4 11 4c5 0 12 0 11-4s-7-2-11 4z" fill="#ffd84a"/>`));
registerArt("talk:takes", svg(`<path d="M10 22c0-6 6-8 14-8s14 2 14 8l2 14c0 5-7 8-16 8S8 41 8 36z" fill="#c98a4b"/>
  <path d="M16 14l3-5h10l3 5" fill="#e0a868"/><path d="M24 24v12M19 31l5 5 5-5" fill="none" stroke="#fff8e0"
  stroke-width="3"/>`));
registerArt("talk:only-if", svg(`<path d="M24 44V27L12 13M24 27l12-14" fill="none" stroke-width="3.5"/>
  <path d="M5 7h11l-3 11zM43 7H32l3 11z" fill="#6fdc7a"/><circle cx="24" cy="27" r="5" fill="#ffd84a"/>`));
registerArt("talk:remembers", svg(`<path d="M13 5h22v38l-11-8-11 8z" fill="#b591e8"/>
  <path d="M24 12l2.6 5.4 5.9.8-4.3 4.1 1 5.8L24 25.3l-5.2 2.8 1-5.8-4.3-4.1 5.9-.8z" fill="#ffe68a"
  stroke-width="1.8"/>`));
registerArt("talk:forgets", svg(`<path d="M13 5h22v38l-11-8-11 8z" fill="#c9cfd9"/>
  <path d="M18 14l12 12M30 14 18 26" fill="none" stroke-width="3"/>`));
registerArt("talk:heals", svg(`<path d="M24 41S6 30 6 17a9 9 0 0 1 18-3 9 9 0 0 1 18 3c0 13-18 24-18 24z"
  fill="#ff6b7d"/><path d="M24 17v12M18 23h12" fill="none" stroke="#fff" stroke-width="3.5"/>`));
registerArt("talk:shop", svg(`<path d="M8 20h32v22H8z" fill="#f4e7c8"/><path d="M5 8h38l-2 12H7z" fill="#ff7a8a"/>
  <path d="M15 8l-2 12M24 8v12M33 8l2 12" fill="none" stroke-width="2"/><path d="M19 42V30h10v12" fill="#c98a4b"/>`));
registerArt("talk:end", svg(`<circle cx="24" cy="24" r="16" fill="#e3e6eb"/><path d="M17 24h14" fill="none"
  stroke-width="4"/>`));
