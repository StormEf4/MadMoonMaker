// Simple mode's words (EASY.md; README.md, "Simple mode: characters"): a bit of words (/text/NAME) opens as the
// game's box with the words written in place (colours and buttons from a toolbar of pictures: no marks shown), the
// box's kind as pictures and what shows it, each a link; the words list (/text) is every bit of words, grouped by who
// says it, each in its box. No message's name is shown.
import { html } from "../lib/html.js";
import { get, join } from "../lib/pointer.js";
import { isSimple } from "../mode.js";
import { manifest } from "../manifest.js";
import { navigate, select } from "../nav.js";
import { store, useProject } from "../store.js";
import { usesOf } from "../refs.js";
import { registerView } from "../views.js";
import { sfx } from "../ui/sfx.js";
import { Art } from "../ui/art.js";
import { lookArt } from "../boss/body.js";
import { MessagePreview } from "./preview.js";
import { messageBox, titleNames } from "./layout.js";
import { BoxWriter } from "./writer.js";
import { EzButton, EzHead, EzSection, Tiles, arr, capital, obj, roomOf, roomWords } from "../people/easy-ui.js";
import { andWords, whoSays } from "../people/story.js";
import "./art.js";
import { pretty, sceneKind } from "../easy/words.js";

const THING = /^\/scenes\/\d+\/rooms\/\d+\/put\/\d+/;
const TALK = /^(\/talks\/[^/]+|\/scenes\/\d+\/rooms\/\d+\/put\/\d+\/talk)\/(\d+)/;
const textOf = (m) => (typeof m === "string" ? m : m && typeof m.text === "string" ? m.text : "");
const BOXES = [["plain", "Plain", "The game's plain box, low on the screen"],
  ["tatl", "Tatl's", "Tatl's own box: her words to Link"], ["sign", "A sign's", "The wooden box of a signpost"],
  ["top", "At the top", "A plain box high on the screen, out of the way"],
  ["bottom", "At the bottom", "A plain box as low on the screen as it goes"]];

// What shows a bit of words: [{who (the group), head (the view's heading), art, words, go}]
export function shownBy(project, name) {
  const out = [];
  for (const u of usesOf("message", name, project)) {
    const thing = (THING.exec(u.ptr) || [])[0];
    const t = thing ? obj(get(project, thing)) : {};
    const talk = TALK.exec(u.ptr);
    const go = (p, chosen) => () => {
      navigate(p);
      if (chosen) select(chosen);
      sfx("open");
    };
    if (talk) {
      const who = whoSays(project, talk[1]);
      const names = who.names.length ? andWords(who.names) : "Nobody yet";
      const first = Number(talk[2]) === 0;
      const art = who.ptrs.length ? artOf(obj(get(project, who.ptrs[0]))) : "talk:says";
      out.push({ who: names, head: `${names}'s words`, art, words: `${names} ${who.names.length > 1 ? "say" : "says"} ` +
        `this ${first ? "first" : "in the conversation"}`, go: go(talk[1]), back: "Back to the conversation" });
    } else if (t.kind === "sign") {
      out.push({ who: "Signs", head: "A sign's words", art: "sign", words: `A sign in ${roomWords(project, roomOf(thing))} shows this`,
                 go: go(roomOf(thing), thing), back: "Back to " + roomWords(project, roomOf(thing)) });
    } else if (t.kind === "boss") {
      out.push({ who: "The boss", head: "The boss's title", art: lookArt(t.look), words: "The boss's title, as its fight begins",
                 go: go(thing), back: "Back to the boss" });
    } else if (t.kind === "person" && /\/shop\//.test(u.ptr)) {
      out.push({ who: pretty(t.name) || "Someone", head: `${pretty(t.name) || "The shopkeeper"}'s words`, art: artOf(t), words: `${pretty(t.name) || "The shopkeeper"} asks ` +
        "this when Link picks something to buy", go: go(thing), back: `Back to ${pretty(t.name) || "the shop"}` });
    } else if (/^\/items\/\d+/.test(u.ptr)) {
      const it = obj(get(project, (/^\/items\/\d+/.exec(u.ptr) || [])[0]));
      out.push({ who: "Items", head: `${it.name || "An item"}'s words`, art: "cat:items", words: `Shown as Link holds up ${it.name || "an item"}`,
                 go: go((/^\/items\/\d+/.exec(u.ptr) || [])[0]), back: `Back to ${it.name || "the item"}` });
    } else if (/^\/scenes\/\d+\/title$/.test(u.ptr)) {
      const sc = u.ptr.replace(/\/title$/, "");
      const kind = sceneKind(obj(get(project, sc)));
      out.push({ who: "Titles", head: `The ${kind}'s name`, art: "box:title", words: `The name of this ${kind}, shown ` +
        "as Link comes in", go: go(sc), back: "Back to the map" });
    } else {
      out.push({ who: "Other words", head: "Words", art: "box:plain", words: thing ? `Shown in ${roomWords(project, roomOf(thing))}` :
        "Shown in the game", go: thing ? go(roomOf(thing), thing) : null });
    }
  }
  return out;
}
const artOf = (t) => (t.kind === "sign" ? "sign" : t.kind === "boss" ? lookArt(t.look) :
  `look:${t.look || "man"}`);

export function WordsView({ ptr }) {
  const project = useProject((p) => p);
  const name = decodeURIComponent(ptr.split("/").pop()).replace(/~1/g, "/").replace(/~0/g, "~");
  const m = get(project, ptr);
  const words = textOf(m);
  const titles = titleNames(project);
  const box = messageBox(project, name, titles);
  const shows = shownBy(project, name);
  const write = (w) => (m && typeof m === "object" ? store.set(join(ptr, "text"), w, "write the words") :
    store.set(ptr, w, "write the words"));
  const setBox = (k) => store.set(ptr, { ...(m && typeof m === "object" ? m : { text: words }), box: k },
    "change its box");
  const back = shows.length && shows[0].go ? { label: shows[0].back || "Back", go: shows[0].go } : { label: "All the words", go: () => {
    navigate("/text");
    sfx("open");
  } };
  return html`<div class="ch ch-words" data-easy="words">
    <${EzHead} art=${`box:${box}`} name=${shows.length ? shows[0].head : "Words"} say=${shows.length ? shows[0].words + "." : "Nothing shows these words yet."} back=${back} />
    <${EzSection} title="The words" name="words" help="Click in the box and type. Pick words, then a colour to paint them.">
      <${BoxWriter} text=${words} onChange=${write} box=${box} manifest=${manifest} name=${name} />
    <//>
    <${EzSection} title="Its box" name="box">
      ${box === "title" ? html`<p class="ch-help">A boss's title card: it shows as the fight begins.</p>` :
        html`<${Tiles} label="Its box" value=${box} cls="small" onPick=${setBox}
          options=${BOXES.map(([k, w, tip]) => ({ id: k, art: `box:${k}`, label: w, tip }))} />`}
    <//>
    <${EzSection} title="What shows it" name="shows">
      <div class="ch-gets">
        ${shows.length ? shows.map((s) => html`<div class="ch-get ch-shows">${s.words}
          ${s.go ? html`<${EzButton} name="show-it" onClick=${s.go}>Show me<//>` : null}</div>`) :
          html`<p class="ch-help">Nothing yet. A person, a sign or a conversation can show them.</p>`}
      </div>
    <//>
  </div>`;
}

export function WordsList() {
  const project = useProject((p) => p);
  const titles = titleNames(project);
  const groups = new Map();
  for (const name of Object.keys(obj(project.text))) {
    const shows = shownBy(project, name);
    const who = shows.length ? shows[0] : { who: "Not used yet", art: "box:plain" };
    if (!groups.has(who.who)) groups.set(who.who, { art: who.art, names: [] });
    groups.get(who.who).names.push(name);
  }
  const RANK = { Signs: 1, "The boss": 2, Items: 3, Titles: 4, "Other words": 5, "Not used yet": 6 };
  const order = [...groups.keys()].sort((a, b) => (RANK[a] || 0) - (RANK[b] || 0));
  return html`<div class="ch ch-wordlist" data-easy="words-list">
    <${EzHead} art="talk:says" name="All the words" say="Every bit of words in your game, by who says it. Click one to write it." />
    ${order.map((who) => html`<${EzSection} key=${who} name=${who} cls="ch-who"
      title=${html`<span class="ch-who-title"><${Art} name=${groups.get(who).art} size=${30} />${who}</span>`}
      actions=${null}>
      <div class="ch-says">${groups.get(who).names.map((name) => {
        const box = messageBox(project, name, titles);
        return html`<button type="button" class=${"ch-say-b " + box} data-message=${name}
          title="Write these words" onClick=${() => {
            navigate(join("/text", name));
            sfx("open");
          }}><${MessagePreview} text=${textOf(obj(project.text)[name]) || " "} box=${box} manifest=${manifest}
            name=${name} scale=${0.9} /></button>`;
      })}</div>
    <//>`)}
  </div>`;
}

registerView({ id: "easy.words", priority: 20, component: WordsView,
               match: (ptr) => (isSimple() && /^\/text\/[^/]+$/.test(ptr) && get(store.project, ptr) !== undefined ? {} :
                 null) });
registerView({ id: "easy.wordlist", priority: 20, component: WordsList,
               match: (ptr) => (isSimple() && ptr === "/text" ? {} : null) });
