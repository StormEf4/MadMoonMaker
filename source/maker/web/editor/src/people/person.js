// A person (makerkit/parts/people.py, the runtime's En_Maker_Person): their look (the game's own people, each by its
// name in words), what they say (their own talk or one the project shares, shown in the talk's view), their hours over
// the three days as a timeline whose stretches are dragged and resized, each saying where they are then (a spot or a
// walk picked on the room's plan), and their shop's stock (items, prices, each item's box). The same editor is the
// inspector of a room's person and the middle view of one chosen in the tree.
import { html, useState } from "../lib/html.js";
import { get, join } from "../lib/pointer.js";
import { navigate } from "../nav.js";
import { store, useProject } from "../store.js";
import { NumberInput } from "../forms/index.js";
import { Button } from "../ui/index.js";
import { FlagPick, flagWords } from "./flags.js";
import { HalfDays, Insp, ItemPick, Line, MessageField, Seg, Where, itemWords, setter, useThing } from "./common.js";
import { HoursTimeline, TimeInput, daysOf, length, stretchWords, toMin, toTime } from "./hours.js";
import { RoomPlan, middleOf, roomGeom, thingSpot } from "./plan.js";
import { LOOKS, messageWords, textOf } from "./words.js";
import { kindOf } from "./talkops.js";
import { PersonMove, moveWords, relook } from "./move.js";
import { modelName } from "../models/catalog.js";
import { PersonLooks, choosePerson } from "../models/settings.js";

const arr = (v) => (Array.isArray(v) ? v : []);
const STOCK_MAX = 8;    // MODSHOP_STOCK_MAX
const HOURS_MAX = 8;    // EN_MAKER_PERSON_HOURS_MAX
const POINTS_MAX = 4;   // EN_MAKER_PERSON_POINTS

const lookWords = (look) => (LOOKS.find(([k]) => k === (look || "man")) || LOOKS[0]);

// The talk's first words, as the maker reads them
export function talkFirstWords(project, talk) {
  const nodes = typeof talk === "string" ? get(project, join("/talks", talk)) : talk;
  for (const n of arr(nodes)) {
    const k = kindOf(n);
    if (k === "say" || k === "ask") {
      const m = project && project.text ? project.text[n[k]] : undefined;
      const w = messageWords(textOf(m));
      return (w.boxes[0] || "").replace(/\n/g, " ");
    }
  }
  return "";
}

function personWords(t, project) {
  const name = t.name || "This person";
  const [, look, about] = lookWords(t.look);
  const talk = typeof t.talk === "string" ? `says the talk ${t.talk}` : Array.isArray(t.talk) ?
    `says a talk of their own` : t.shop ? "goes straight to the counter" : "says nothing";
  const hours = arr(t.hours);
  const when = hours.length ? `Here ${hours.map(stretchWords).join("; ")}; away otherwise` : "Here at all hours";
  const shop = t.shop ? ` Sells ${arr(t.shop.items).map((it) => `${itemWords(project, it && it.item)} for ${it &&
    it.price} Rupees`).join(", ") || "nothing yet"}.` : "";
  const does = t.act && !t.model ? ` They do a move over and over: ${moveWords(t.act).toLowerCase()}.` : "";
  return `${name}: ${t.model ? modelName(t.model) : `${look.toLowerCase()} (${about})`}, who ${talk}. ${when}.${does}${shop}`;
}

export function PersonEditor({ ptr, wide = false }) {
  const { value: t, room, si, k } = useThing(ptr);
  const project = useProject((p) => p);
  const set = setter(ptr);
  const look = t.look || "man";
  const pick = (key) => {
    if (key === look && !t.model) return;
    const v = { ...store.get(ptr), look: key };
    if (key === "man") delete v.look;
    delete v.model;
    delete v.model_look;
    store.set(ptr, relook(v, key), "change their look");
  };
  return html`<${Insp} ptr=${ptr} kind="person" say=${personWords(t, project)} wide=${wide}>
    <section class="pp-part" data-part="look"><h3>Look</h3>
      <div class="pp-looks" role="radiogroup" aria-label="their look">${LOOKS.map(([key, w, about]) => html`<button
        type="button" key=${key} role="radio" aria-checked=${!t.model && key === look} data-look=${key}
        class=${"pp-look" + (!t.model && key === look ? " on" : "")} title=${about} onClick=${() => pick(key)}>
        <strong>${w}</strong><span>${about}</span></button>`)}<button type="button" role="radio" data-look="any"
        aria-checked=${!!t.model} class=${"pp-look" + (t.model ? " on" : "")} onClick=${() => choosePerson(ptr)}>
        <strong>Anyone else</strong><span>any character, creature or animal in the game</span></button></div>
      ${t.model ? html`<${PersonLooks} ptr=${ptr} t=${t} full />` : null}
      <div class="pp-twin">
        <${Line} label="Size" ptr=${join(ptr, "scale")} help="1 is the usual"><${NumberInput} small value=${t.scale}
          s=${{ type: "number", minimum: 0.02, maximum: 10 }} label="size" placeholder="1"
          onChange=${(v) => set("scale", v, "change their size")} /><//>
        <${Line} label="Talk range" ptr=${join(ptr, "range")} help="How near Link talks to them (0: the usual)">
          <${NumberInput} small value=${t.range} s=${{ type: "integer", minimum: 0, maximum: 1000 }} label="talk range"
            placeholder="0" onChange=${(v) => set("range", v || undefined, "change their talk's range")} /><//>
        <${Line} label="Turns to Link" ptr=${join(ptr, "turns")}><label class="check"><input type="checkbox"
          checked=${t.turns !== false} onChange=${(e) => set("turns", e.currentTarget.checked ? undefined : false,
          "change whether they turn")} /><span>They turn to face Link as he comes near</span></label><//>
      </div>
    </section>
    ${t.model ? null : html`<section class="pp-part" data-part="move"><h3>What they do</h3>
      <${PersonMove} ptr=${ptr} t=${t} /></section>`}
    <${TalkPart} ptr=${ptr} t=${t} project=${project} />
    <${HoursPart} ptr=${ptr} t=${t} room=${room} si=${si} k=${k} />
    <${ShopPart} ptr=${ptr} t=${t} si=${si} />
    <section class="pp-part" data-part="where"><h3>Where</h3>
      <${Where} ptr=${ptr} value=${t} room=${room} />
      <${HalfDays} ptr=${ptr} value=${t} />
    </section>
  <//>`;
}

// ------------------------------------------------------------------------------------------------------- their talk

function TalkPart({ ptr, t, project }) {
  const talks = Object.keys(project && project.talks && typeof project.talks === "object" ? project.talks : {});
  const mode = typeof t.talk === "string" ? "shared" : Array.isArray(t.talk) ? "own" : "none";
  const set = setter(ptr);
  const base = (t.name || "person").replace(/\W+/g, "_");
  const freshMsg = () => {
    const names = Object.keys((project && project.text) || {});
    for (let i = 1; ; i++) if (!names.includes(`${base}_${i}`)) return `${base}_${i}`;
  };
  const own = () => store.batch("give them a talk of their own", () => {
    const m = freshMsg();
    if (!store.get("/text") || typeof store.get("/text") !== "object") store.set("/text", {});
    store.insert(join("/text", m), "Hello!");
    store.set(join(ptr, "talk"), [{ say: m }]);
  });
  const share = () => {
    let name = base;
    for (let i = 2; talks.includes(name); i++) name = base + i;
    store.batch("share their talk as " + name, () => {
      if (!store.get("/talks") || typeof store.get("/talks") !== "object") store.set("/talks", {});
      store.insert(join("/talks", name), t.talk);
      store.set(join(ptr, "talk"), name);
    });
  };
  const words = mode === "none" ? "" : talkFirstWords(project, t.talk);
  const go = () => navigate(mode === "shared" ? join("/talks", t.talk) : join(ptr, "talk"));
  return html`<section class="pp-part" data-part="talk"><h3>What they say</h3>
    <${Seg} label="their talk" value=${mode} onChange=${(v) => {
      if (v === "none") set("talk", undefined, "they say nothing");
      else if (v === "own") own();
      else if (talks.length) set("talk", talks[0], "they say a shared talk");
    }} options=${[["own", "A talk of their own"], ["shared", "A shared talk", talks.length ? "" :
      "The project has no shared talks yet"], ["none", t.shop ? "Only the counter" : "Nothing"]]} />
    ${mode === "shared" ? html`<${Line} label="The talk" ptr=${join(ptr, "talk")}>
      <select class="in" aria-label="the shared talk" value=${t.talk}
        onChange=${(e) => set("talk", e.currentTarget.value, "change their talk")}>
        ${!talks.includes(t.talk) ? html`<option value=${t.talk}>${t.talk} (no such talk)</option>` : null}
        ${talks.map((n) => html`<option value=${n}>${n}</option>`)}</select><//>` : null}
    ${mode !== "none" ? html`<div class="pp-talkline">
      ${words ? html`<div class="pp-bubble small"><span>${words}</span></div>` : null}
      <div class="pp-inline"><${Button} small icon="right" onClick=${go} data-go="talk">Show the talk<//>
        ${mode === "own" ? html`<${Button} small icon="copy" onClick=${share}
          title="Make it one of the project's talks, which others can say too">Share it<//>` : null}</div>
    </div>` : null}
    ${t.shop && mode !== "none" ? html`<p class="pp-sub">With a shop, their talk reaches the counter where it says
      "Open the shop".</p>` : null}
  </section>`;
}

// ------------------------------------------------------------------------------------------------------ their hours

function HoursPart({ ptr, t, room, si, k }) {
  const hours = arr(t.hours);
  const [sel, setSel] = useState(0);
  const hp = join(ptr, "hours");
  const write = (list, label) => {
    if (list.length) store.set(hp, list, label);
    else store.remove(hp, label);
  };
  const g = roomGeom(room);
  const here = thingSpot(g, t) || middleOf(g);
  const add = (day, minute) => {
    if (hours.length >= HOURS_MAX) return;
    const h = { from: toTime(minute), to: toTime(minute + 180) };
    if (day) h.days = [day];
    write([...hours, h], "add a stretch to their hours");
    setSel(hours.length);
  };
  const i = Math.min(sel, hours.length - 1);
  const h = hours[i];
  const put = (next, label) => write(hours.map((x, j) => (j === i ? next : x)), label);
  return html`<section class="pp-part" data-part="hours"><h3>Hours</h3>
    ${hours.length ? html`
      <${HoursTimeline} hours=${hours} selected=${i} onSelect=${setSel} onChange=${write}
        onAdd=${hours.length < HOURS_MAX ? add : null} />
      <p class="pp-sub">Where stretches cross, the first holds. Away, they're not there to see or talk to.
        Double-click an empty part of a day to add a stretch.</p>
      ${h ? html`<${Stretch} key=${i} h=${h} i=${i} count=${hours.length} put=${put} si=${si} room=${room} k=${k}
        ptr=${join(hp, i)} here=${here}
        onMove=${(d) => {
          const j = i + d;
          if (j < 0 || j >= hours.length) return;
          const list = hours.slice();
          [list[i], list[j]] = [list[j], list[i]];
          write(list, d < 0 ? "move a stretch of the hours up" : "move a stretch of the hours down");
          setSel(j);
        }}
        onDelete=${() => {
          write(hours.filter((_, j) => j !== i), "take a stretch out of their hours");
          setSel(Math.max(0, i - 1));
        }} />` : null}
      ${hours.length < HOURS_MAX ? html`<div class="pp-actions"><${Button} small icon="plus"
        onClick=${() => add(null, 18 * 60)}>Another stretch<//></div>` : null}` :
      html`<p class="pp-plain">Here at every hour of the three days.</p>
        <div class="pp-actions"><${Button} small icon="plus" onClick=${() => {
          write([{ from: "6:00", to: "18:00" }], "give them hours");
          setSel(0);
        }}>Give them hours<//></div>`}
  </section>`;
}

function Stretch({ h, i, count, put, si, room, k, ptr, here, onMove, onDelete }) {
  const days = daysOf(h);
  const all = length(h) === 1440;
  const where = Array.isArray(h.walk) ? "walk" : Array.isArray(h.at) ? "at" : "home";
  const toggleDay = (d) => {
    const next = days.includes(d) ? days.filter((x) => x !== d) : [...days, d].sort();
    if (!next.length) return;
    const out = { ...h };
    if (next.length === 3) delete out.days;
    else out.days = next;
    put(out, "change a stretch's days");
  };
  const setWhere = (v) => {
    const out = { ...h };
    delete out.at;
    delete out.walk;
    if (v === "at") out.at = [here[0], here[1], here[2]];
    if (v === "walk") out.walk = [[here[0], here[1], here[2]], [here[0] + 120, here[1], here[2]]];
    put(out, v === "home" ? "stand where they're put" : v === "at" ? "stand at a spot" : "walk");
  };
  const things = arr(room.put);
  return html`<div class="pp-stretch" data-stretch=${i} data-ptr=${ptr}>
    <div class="pp-stretch-head"><strong>Stretch ${i + 1}</strong><span class="pp-sub">${stretchWords(h)}</span>
      <span class="pp-grow" />
      <${Button} small icon="up" title="Earlier in the list: it holds first" disabled=${i === 0}
        onClick=${() => onMove(-1)} />
      <${Button} small icon="down" title="Later in the list" disabled=${i === count - 1} onClick=${() => onMove(1)} />
      <${Button} small icon="x" title="Take this stretch out" onClick=${onDelete} /></div>
    <${Line} label="When" ptr=${join(ptr, "from")}>
      <div class="pp-inline">
        ${all ? html`<span class="pp-plain">All day</span>` : html`<span class="pp-sub">from</span>
          <${TimeInput} value=${h.from || "0:00"} label="from" onChange=${(v) => put({ ...h, from: v },
            "change when a stretch starts")} />
          <span class="pp-sub">to</span><${TimeInput} value=${h.to || "0:00"} label="to"
            onChange=${(v) => put({ ...h, to: v }, "change when a stretch ends")} />`}
        <label class="check"><input type="checkbox" checked=${all} onChange=${(e) => put(e.currentTarget.checked ?
          { ...h, from: "6:00", to: "6:00" } : { ...h, from: "6:00", to: "18:00" }, "change a stretch's hours")} />
          <span>all day</span></label>
      </div><//>
    <${Line} label="Days" ptr=${join(ptr, "days")}><div class="pp-days">${[1, 2, 3].map((d) => html`<label key=${d}
      class=${days.includes(d) ? "on" : ""}><input type="checkbox" checked=${days.includes(d)}
      onChange=${() => toggleDay(d)} /><span>Day ${d}</span></label>`)}</div><//>
    <${Line} label="Where" ptr=${join(ptr, where === "walk" ? "walk" : "at")}>
      <${Seg} label="where they are" value=${where} onChange=${setWhere}
        options=${[["home", "Where they're put"], ["at", "At a spot"], ["walk", "Walking"]]} />
      ${where === "at" ? html`<${RoomPlan} room=${room} things=${things} current=${k} height=${170}
          label="the spot they stand at" spot=${[h.at[0], h.at[2]]}
          onSpot=${(x, z, y) => put({ ...h, at: [x, y, z] }, "change where they stand")} />
        <div class="pp-sub">At ${h.at.join(", ")}: click the plan to move it</div>` : null}
      ${where === "walk" ? html`<${RoomPlan} room=${room} things=${things} current=${k} height=${170}
          label="the points they walk" points=${h.walk} maxPoints=${POINTS_MAX}
          onPoints=${(list) => put({ ...h, walk: list }, "change their walk")} />
        <div class="pp-walk-list">${h.walk.map((p, n) => html`<span key=${n} class="pp-chip">${n + 1}: ${arr(p)
          .join(", ")}${h.walk.length > 2 ? html`<button type="button" title="Take this point out"
          onClick=${() => put({ ...h, walk: h.walk.filter((_, j) => j !== n) }, "take a point out of their walk")}>
          x</button>` : null}</span>`)}</div>
        <div class="pp-sub">From point 1 at ${all ? "the day's start" : h.from} to point ${h.walk.length} at
          ${all ? "its end" : h.to}, at an even pace. Click the plan to add a point (up to ${POINTS_MAX}); drag one to
          move it.</div>` : null}
    <//>
    <${Line} label="Only while" ptr=${join(ptr, "when")} help=${h.when !== undefined ?
      `Here then only while ${flagWords(h.when)} is set` : ""}>
      <${FlagPick} si=${si} allow=${["p", "s", "c", "o", "r"]} value=${h.when} self=${join(ptr, "when")}
        blank="Always (no flag)" label="the flag it needs" onChange=${(v) => {
          const out = { ...h };
          if (v === undefined) delete out.when;
          else out.when = v;
          put(out, "change the flag a stretch needs");
        }} /><//>
  </div>`;
}

// ------------------------------------------------------------------------------------------------------ their shop

function ShopPart({ ptr, t, si }) {
  const sp = join(ptr, "shop");
  const shop = t.shop && typeof t.shop === "object" ? t.shop : null;
  const items = arr(shop && shop.items);
  const base = (t.name || "shop").replace(/\W+/g, "_");
  const newMessage = (words) => {
    const names = Object.keys(store.get("/text") || {});
    let n = `${base}_item`;
    for (let i = 2; names.includes(n); i++) n = `${base}_item${i}`;
    if (!store.get("/text") || typeof store.get("/text") !== "object") store.set("/text", {});
    store.insert(join("/text", n), words);
    return n;
  };
  const box = (item, price) => `${item}: ${price} Rupees.\n{three-choice}{green}I'll buy it\nSomething else\nNo thanks{/}`;
  const open = () => store.batch("open a shop", () => {
    const text = newMessage(box("A Red Potion", 30));
    store.set(sp, { items: [{ item: "GI_POTION_RED_BOTTLE", price: 30, text }] });
  });
  const addItem = () => store.batch("add an item to the shop", () => {
    const text = newMessage(box("A Piece of Heart", 50));
    store.insert(join(sp, "items", "-"), { item: "GI_HEART_PIECE", price: 50, text });
  });
  const setItem = (n, key, v, label) => {
    const p = join(sp, "items", n, key);
    if (v === undefined) store.remove(p, label);
    else store.set(p, v, label);
  };
  return html`<section class="pp-part" data-part="shop"><h3>Shop</h3>
    ${shop ? html`
      <table class="pp-stock">
        <thead><tr><th>Sells</th><th>Price</th><th>Its box (buy, something else, no thanks)</th><th>Sold</th><th /></tr>
        </thead>
        <tbody>${items.map((it, n) => html`<tr key=${n} data-ptr=${join(sp, "items", n)} data-item=${n}>
          <td><${ItemPick} own give value=${it && it.item} label="what it sells"
            onChange=${(v) => setItem(n, "item", v, "change what the shop sells")} /></td>
          <td><div class="pp-inline"><${NumberInput} small value=${it && it.price}
            s=${{ type: "integer", minimum: 0, maximum: 999 }} label="price"
            onChange=${(v) => setItem(n, "price", v, "change a price")} /><span class="pp-sub">Rupees</span></div></td>
          <td><${MessageField} name=${it && it.text} base=${base + "_item"} label="its box"
            words=${box("This", it && it.price)} onPick=${(m) => setItem(n, "text", m, "change an item's box")} /></td>
          <td><${FlagPick} si=${si} allow=${["p", "s"]} value=${it && it.once} self=${join(sp, "items", n, "once")}
            blank="Again and again" note=${false} label="sold once, by a flag"
            onChange=${(v) => setItem(n, "once", v, "change whether it's sold once")} /></td>
          <td><button type="button" class="btn btn-s btn-icon" title="Take it off the counter" disabled=${items.length < 2}
            onClick=${() => store.remove(join(sp, "items", n), "take an item off the counter")}>x</button></td>
        </tr>`)}</tbody>
      </table>
      <div class="pp-actions">
        ${items.length < STOCK_MAX ? html`<${Button} small icon="plus" onClick=${addItem}>Another item<//>` : null}
        <${Button} small icon="x" onClick=${() => store.remove(sp, "close the shop")}>Close the shop<//>
      </div>
      <details class="pp-counter"><summary>The counter's own boxes</summary>
        <p class="pp-sub">Each is the part's own plain words unless you choose a message.</p>
        ${[["welcome", "Welcome"], ["no_room", "No room"], ["no_money", "Too few Rupees"], ["thanks", "Thanks"],
           ["sold_out", "Sold out"]].map(([key, w]) => html`<${Line} key=${key} label=${w} ptr=${join(sp, key)}>
          <div class="pp-inline">${shop[key] !== undefined ? html`<${MessageField} name=${shop[key]}
            base=${base + "_" + key} label=${w} onPick=${(m) => store.set(join(sp, key), m, "change the counter's " + w)} />
            <${Button} small icon="x" title="Back to the plain words"
              onClick=${() => store.remove(join(sp, key), "the counter's own words")} />` :
            html`<span class="pp-plain">The plain words</span><${Button} small icon="plus" onClick=${() =>
              store.batch("the counter's own " + w, () => store.set(join(sp, key), newMessage(w + "!")))}>Write
              its own<//>`}</div><//>`)}
      </details>` :
      html`<p class="pp-plain">They sell nothing.</p><div class="pp-actions"><${Button} small icon="plus"
        onClick=${open}>Open a shop<//></div>`}
  </section>`;
}

export { toMin };
