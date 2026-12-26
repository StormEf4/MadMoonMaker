// A person in simple mode (EASY.md; README.md, "Simple mode: characters"): their look as picture tiles (our own
// symbols), their name (the maker's), what they say (the conversation's first boxes, and a button that opens it),
// when they're around (the three days, morning to night, a block each part of a day), and their shop (items with
// prices). Everything else of theirs stays as it is: advanced mode shows it.
import { html, useState } from "../lib/html.js";
import { get, join } from "../lib/pointer.js";
import { manifest } from "../manifest.js";
import { navigate } from "../nav.js";
import { store, useProject } from "../store.js";
import { freshName } from "../refs.js";
import { sfx } from "../ui/sfx.js";
import { Art } from "../ui/art.js";
import { MessagePreview } from "../text/preview.js";
import { messageBox } from "../text/layout.js";
import { ItemChooser, ItemPic, itemLabel } from "../items/pics.js";
import { LOOK_WORDS, lookWord } from "./art.js";
import { EzButton, EzHead, EzSection, Tiles, arr, backToRoom, capital, obj, slug, undoToast } from "./easy-ui.js";
import { kindOf, resolve } from "./talkops.js";
import { HoursTimeline } from "./hours.js";
import { PersonMove, relook } from "./move.js";
import { gameItems } from "./words.js";
import { itemWords } from "./story.js";
import { pretty } from "../easy/words.js";
import { modelArt, modelName, personArt } from "../models/catalog.js";
import { PersonLooks, choosePerson } from "../models/settings.js";

const textOf = (m) => (typeof m === "string" ? m : m && typeof m.text === "string" ? m.text : "");
const QUARTERS = [["Morning", "sun"], ["Afternoon", "sun"], ["Evening", "moon"], ["Night", "moon"]];
const Q_TIMES = ["6:00", "12:00", "18:00", "0:00", "6:00"];

// ------------------------------------------------------------------------------------------- when they're around

const toMin = (s) => {
  const m = /^(\d{1,2}):(\d{2})$/.exec(typeof s === "string" ? s.trim() : "");
  return m ? (+m[1] * 60 + +m[2]) % 1440 : null;
};
const axis = (min) => (min - 360 + 1440) % 1440;

// Their hours as blocks: [[day 1's four parts], [day 2's], [day 3's]] of true or false, or null where a stretch is
// more than a block can say (a spot, a walk, a flag, a time between the parts' edges)
export function hoursAsBlocks(hours) {
  const list = arr(hours);
  if (!list.length) return [0, 1, 2].map(() => [true, true, true, true]);
  const out = [0, 1, 2].map(() => [false, false, false, false]);
  for (const h of list) {
    if (!h || typeof h !== "object" || h.at || h.walk || h.when !== undefined) return null;
    const f = toMin(h.from || "0:00"), t = toMin(h.to || "0:00");
    if (f === null || t === null || f % 360 || t % 360) return null;
    const a = axis(f) / 360;
    let b = axis(t) / 360;
    if (b === 0 || f === t) b = 4;
    const days = Array.isArray(h.days) && h.days.length ? h.days : [1, 2, 3];
    const span = a < b ? [...Array(b - a).keys()].map((k) => a + k) : [...Array(4 - a).keys()].map((k) => a + k)
      .concat([...Array(b).keys()]);
    for (const d of days) if (d >= 1 && d <= 3) for (const q of span) out[d - 1][q] = true;
  }
  return out;
}

// Blocks as hours: each day's runs of parts, the same runs of several days as one stretch; every block: none (always)
export function blocksAsHours(blocks) {
  if (blocks.every((d) => d.every(Boolean))) return [];
  const runs = new Map();
  blocks.forEach((day, d) => {
    for (let q = 0; q < 4;) {
      if (!day[q]) {
        q++;
        continue;
      }
      let e = q;
      while (e < 4 && day[e]) e++;
      const key = `${q}-${e}`;
      if (!runs.has(key)) runs.set(key, []);
      runs.get(key).push(d + 1);
      q = e;
    }
  });
  return [...runs].map(([key, days]) => {
    const [q, e] = key.split("-").map(Number);
    const h = q === 0 && e === 4 ? { from: "6:00", to: "6:00" } : { from: Q_TIMES[q], to: Q_TIMES[e] };
    if (days.length < 3) h.days = days;
    return h;
  });
}

// The blocks in words: "every day, all day", "on day 1 from morning to evening"...
export function blocksWords(blocks) {
  if (!blocks) return "at the hours set in advanced mode";
  const part = (day) => {
    const on = day.map((v, q) => (v ? q : -1)).filter((q) => q >= 0);
    if (on.length === 4) return "all day";
    if (!on.length) return "";
    const names = ["morning", "afternoon", "evening", "night"];
    const contiguous = on.every((q, i) => i === 0 || q === on[i - 1] + 1);
    if (contiguous && on.length > 1) return `from ${names[on[0]]} to ${names[on[on.length - 1]]}`;
    return "in the " + on.map((q) => names[q]).join(" and the ").replace("the night", "night");
  };
  const words = blocks.map(part);
  if (words.every((w) => w === words[0])) return `every day, ${words[0]}`;
  return words.map((w, d) => (w ? `on day ${d + 1} ${w}` : "")).filter(Boolean).join("; ");
}

function Hours({ ptr, t }) {
  const blocks = hoursAsBlocks(t.hours);
  const [sel, setSel] = useState(0);
  if (!blocks) {
    return html`<div class="ch-hours-old">
      <p class="ch-note">Their hours walk a path or wait for something, so they're set as stretches of time: drag one to
        move it, or its ends to change when it starts and stops.</p>
      <${HoursTimeline} hours=${arr(t.hours)} selected=${sel} onSelect=${setSel} onAdd=${null}
        onChange=${(list, label) => store.set(join(ptr, "hours"), list, label)} />
    </div>`;
  }
  const flip = (d, q) => {
    const next = blocks.map((day) => day.slice());
    next[d][q] = !next[d][q];
    if (next.every((day) => day.every((v) => !v))) return;  // (never nowhere: they'd never be seen)
    const hours = blocksAsHours(next);
    if (hours.length) store.set(join(ptr, "hours"), hours, "change when they're around");
    else if (store.get(join(ptr, "hours")) !== undefined) store.remove(join(ptr, "hours"), "around at every hour");
    sfx(next[d][q] ? "place" : "erase");
  };
  return html`<div class="ch-days" role="grid" aria-label="when they're around">
    <div class="ch-days-head"><span />${QUARTERS.map(([w, pic]) => html`<span key=${w}><i class=${"ch-" + pic} />${w}
      </span>`)}</div>
    ${blocks.map((day, d) => html`<span class="ch-day-label" key=${"l" + d}>Day ${d + 1}</span>
      ${day.map((on, q) => html`<button type="button" key=${d + "-" + q} class=${"ch-q" + (on ? " on" : "") +
        (q >= 2 ? " night" : "")} data-day=${d + 1} data-part=${q} aria-pressed=${on}
        title=${`Day ${d + 1}, ${QUARTERS[q][0].toLowerCase()}: ${on ? "here (click: away)" : "away (click: here)"}`}
        onClick=${() => flip(d, q)}>${on ? "Here" : "Away"}</button>`)}`)}
  </div>`;
}

// ----------------------------------------------------------------------------------------------- what they say

// The first boxes of a talk, along its first way: [message name]
function firstBoxes(project, nodes, n = 2) {
  const out = [];
  const list = arr(nodes);
  const seen = new Set();
  for (let i = 0; i >= 0 && i < list.length && out.length < n && !seen.has(i);) {
    seen.add(i);
    const node = list[i];
    const k = kindOf(node);
    if ((k === "say" || k === "ask") && obj(project.text)[node[k]] !== undefined) out.push(node[k]);
    const nx = k === "if" || k === "pay" ? node.else : k === "ask" ? arr(node.choices)[0] : node && node.next;
    i = resolve(list, nx);
  }
  return out;
}

function Talk({ ptr, t, project }) {
  const shared = typeof t.talk === "string";
  const talkPtr = shared ? join("/talks", t.talk) : join(ptr, "talk");
  const nodes = shared ? get(project, talkPtr) : t.talk;
  const boxes = Array.isArray(nodes) ? firstBoxes(project, nodes) : [];
  const open = () => {
    navigate(talkPtr);
    sfx("open");
  };
  const give = () => {
    const msg = freshName("message", `${slug(t.name, "person")}_says`);
    store.batch("give them words", () => {
      if (!store.get("/text") || typeof store.get("/text") !== "object") store.set("/text", {});
      store.insert(join("/text", msg), `Hello there!`);
      store.set(join(ptr, "talk"), t.shop ? [{ say: msg, next: "shop" }, { name: "shop", shop: true }] : [{ say: msg }]);
    });
    sfx("place");
    navigate(join(ptr, "talk"));
  };
  if (!Array.isArray(nodes)) {
    return html`<div class="ch-row"><p class="ch-note">${t.shop ? "They go straight to their counter." :
      "They don't say anything yet."}</p><${EzButton} art="talk:says" kind="go" name="give-words" onClick=${give}>
      Give them words<//></div>`;
  }
  const others = shared ? arr(project.scenes).flatMap((s) => arr(s && s.rooms).flatMap((r) => arr(r && r.put)))
    .filter((x) => x && x !== t && x.talk === t.talk && (x.kind === "person" || x.kind === "sign")) : [];
  return html`<div class="ch-lines">
    ${boxes.map((m) => html`<button type="button" key=${m} class="ch-bubble" title="Open the conversation"
      onClick=${open}><${MessagePreview} text=${textOf(project.text[m])} box=${messageBox(project, m)}
      manifest=${manifest} name=${m} scale=${1.25} /></button>`)}
    ${others.length ? html`<p class="ch-note small">${others.map((x) => pretty(x.name) || "Someone").join(", ")}
      ${others.length === 1 ? "says" : "say"} the same words.</p>` : null}
    <${EzButton} art="talk:asks" kind="go" name="open-talk" onClick=${open}>Open the conversation<//>
  </div>`;
}

// ------------------------------------------------------------------------------------------------- their shop

const SELL_BOX = (words, price) => `${words}: ${price} Rupee${price === 1 ? "" : "s"}.\n{three-choice}{green}I'll ` +
  "buy it\nSomething else\nNo thanks{/}";
const sellWords = (project, item) => capital(itemWords(project, item));

// The first thing a person can sell: the project's first item, or a red potion
function firstWare(project) {
  const own = arr(project.items).find((x) => x && (x.id || x.name));
  if (own) return own.id || own.name;
  const all = gameItems({ give: true }).flatMap((g) => g.items.map((i) => i.id));
  return all.includes("GI_POTION_RED_BOTTLE") ? "GI_POTION_RED_BOTTLE" : all[0] || "GI_HEART_PIECE";
}

// Something sold by a person (their shop opened if it isn't yet), one step of the undo: its ware's pointer
export function sellWare(personPtr, item, price = 20) {
  const t = obj(store.get(personPtr));
  const shop = t.shop && typeof t.shop === "object" ? t.shop : null;
  const text = freshName("message", `${slug(t.name, "shop")}_sells`);
  const ware = { item, price, text };
  return store.batch("sell it", () => {
    if (!store.get("/text") || typeof store.get("/text") !== "object") store.set("/text", {});
    store.set(join("/text", text), SELL_BOX(sellWords(store.project, item), price));
    if (!shop) store.set(join(personPtr, "shop"), { items: [ware] });
    else store.set(join(personPtr, "shop", "items"), [...arr(shop.items), ware]);
    return join(personPtr, "shop", "items", String(shop ? arr(shop.items).length : 0));
  });
}

function Shop({ ptr, t, project }) {
  const [choosing, setChoosing] = useState(false);
  const sp = join(ptr, "shop");
  const shop = t.shop && typeof t.shop === "object" ? t.shop : null;
  const wares = arr(shop && shop.items);
  const stem = `${slug(t.name, "shop")}_sells`;
  const newWare = (item, price, also = []) => {
    const text = freshName("message", stem, store.project, also);
    return { ware: { item, price, text }, msg: [text, SELL_BOX(sellWords(store.project, item), price)] };
  };
  const writeMsg = ([name, words]) => {
    if (!store.get("/text") || typeof store.get("/text") !== "object") store.set("/text", {});
    store.set(join("/text", name), words);
  };
  const open = () => {
    const w = newWare(firstWare(project), 20);
    store.batch("open a shop", () => {
      writeMsg(w.msg);
      store.set(sp, { items: [w.ware] });
    });
    sfx("place");
  };
  const add = (item) => {
    setChoosing(false);
    const w = newWare(item, 20);
    store.batch("sell something more", () => {
      writeMsg(w.msg);
      store.insert(join(sp, "items", "-"), w.ware);
    });
    sfx("place");
  };
  // a ware's item or price changed: its box's first line follows while it's the one made for it
  const change = (n, next, label) => {
    const old = wares[n];
    store.batch(label, () => {
      store.set(join(sp, "items", n), next);
      const words = textOf(get(store.project, join("/text", old.text)));
      const made = SELL_BOX(sellWords(store.project, old.item), old.price);
      if (typeof old.text === "string" && words === made) {
        const cur = get(store.project, join("/text", old.text));
        const text = SELL_BOX(sellWords(store.project, next.item), next.price);
        store.set(join("/text", old.text), cur && typeof cur === "object" ? { ...cur, text } : text);
      }
    });
  };
  const remove = (n) => {
    const label = itemLabel(project, wares[n].item);
    if (wares.length <= 1) store.remove(sp, "close the shop");
    else store.remove(join(sp, "items", n), "stop selling " + label);
    sfx("erase");
    undoToast(wares.length <= 1 ? "The shop is closed." : `${label} is off the counter.`);
  };
  if (!shop) {
    return html`<div class="ch-row"><p class="ch-note">They don't sell anything.</p>
      <${EzButton} art="talk:shop" name="open-shop" onClick=${open}>Open a shop<//></div>`;
  }
  return html`<div class="ch-wares">
    ${wares.map((w, n) => html`<div class="ch-ware" key=${n} data-ware=${n}>
      <button type="button" class="ch-x" title="Stop selling it" aria-label="stop selling it"
        onClick=${() => remove(n)}>\u00d7</button>
      <${ItemPic} project=${project} item=${w.item} size=${52} />
      <span class="ch-ware-name">${itemLabel(project, w.item)}</span>
      <div class="ch-price" title="Its price in Rupees">
        <button type="button" aria-label="cheaper" onClick=${() => change(n, { ...w, price: Math.max(0, w.price - 5) },
          "change a price")}>\u2212</button>
        <input type="number" min="0" max="999" value=${w.price} aria-label="its price"
          onChange=${(e) => {
            const v = Math.max(0, Math.min(999, Math.round(Number(e.currentTarget.value) || 0)));
            if (v !== w.price) change(n, { ...w, price: v }, "change a price");
          }} />
        <button type="button" aria-label="dearer" onClick=${() => change(n, { ...w, price: Math.min(999, w.price + 5) },
          "change a price")}>+</button>
      </div>
      <span class="ch-note small">Rupees</span>
    </div>`)}
    ${wares.length < 8 ? html`<div class="ch-pop-wrap"><button type="button" class="ch-add-tile" data-opens-pop
      data-act="add-ware" onClick=${() => setChoosing(!choosing)}><${Art} name="cat:items" size=${40} />
      <span>Sell something</span></button>
      ${choosing ? html`<${ItemChooser} title="What do they sell?" onPick=${add} onClose=${() => setChoosing(false)} />` :
        null}</div>` : null}
  </div>`;
}

// ---------------------------------------------------------------------------------------------- the person view

export function PersonSimple({ ptr }) {
  const project = useProject();
  const value = useProject((p) => get(p, ptr));
  const t = obj(value);
  const [, word] = lookWord(t.look);
  const name = typeof t.name === "string" ? t.name : "";
  const blocks = hoursAsBlocks(t.hours);
  const talks = typeof t.talk === "string" || Array.isArray(t.talk);
  const looks = t.model ? `looks like ${modelName(t.model)} and` :
    `is ${/^[AEIOU]/.test(word) ? "an" : "a"} ${word.toLowerCase()} who`;
  const pickLook = (k) => {
    if (k === "any") {
      choosePerson(ptr);
      return;
    }
    const v = { ...store.get(ptr), look: k };
    delete v.model;
    delete v.model_look;
    store.set(ptr, relook(v, k), "change their look");
  };
  const say = `${pretty(name) || "This person"} ${looks} ${
    talks ? "talks to Link" : "says nothing yet"}${t.shop ? " and sells things" : ""}. Around ${blocksWords(blocks)}.`;
  return html`<div class="ch ch-person" data-ptr=${ptr} data-easy="person">
    <${EzHead} art=${personArt(t)} name=${name}
      placeholder="Their name"
      onName=${(v) => (v ? store.set(join(ptr, "name"), v, "name them") : store.remove(join(ptr, "name"), "name them"))}
      say=${say} back=${backToRoom(project, ptr)} />
    <${EzSection} title="Their look" name="look">
      <${Tiles} label="their look" value=${t.model ? "any" : t.look || "man"} options=${[...LOOK_WORDS.map(
        ([k, w, tip]) => ({ id: k, art: "look:" + k, label: w, tip })), { id: "any", art: t.model ? modelArt(t.model,
        t.model_look) : "group:people", label: "Anyone else", tip: "Any character, creature or animal in the game" }]}
        onPick=${pickLook} />
      ${t.model ? html`<${PersonLooks} ptr=${ptr} t=${t} />` : null}
    <//>
    ${t.model ? null : html`<${EzSection} title="What they do" name="move"><${PersonMove} ptr=${ptr} t=${t} Act=${EzButton} /><//>`}
    <${EzSection} title="What they say" name="talk"><${Talk} ptr=${ptr} t=${t} project=${project} /><//>
    <${EzSection} title="When they're around" name="hours"
      help="Click a part of a day to have them there or away. Away, Link can't see them or talk to them.">
      <${Hours} ptr=${ptr} t=${t} /><//>
    <${EzSection} title="Their shop" name="shop"><${Shop} ptr=${ptr} t=${t} project=${project} /><//>
  </div>`;
}
