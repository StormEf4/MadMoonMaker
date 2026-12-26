// Simple mode's items (EASY.md; README.md, "Simple mode: characters"): an item of the project's (/items/N) opens as
// its name, its picture (painted, big), what it does as pictures, its few numbers as sliders in plain words, and where
// Link gets it, with buttons that lay it in a room or have a person sell it (a chest's own bubble puts it in one). The
// palette's Items: each of the project's items, put in the room where it's clicked, "New item", and the ready-made ones
// (ready.js).
import { html, useState } from "../lib/html.js";
import { get, join } from "../lib/pointer.js";
import { isSimple } from "../mode.js";
import { navigate, select } from "../nav.js";
import { store, useProject } from "../store.js";
import { freshName, usesOf } from "../refs.js";
import { registerView } from "../views.js";
import { registerPart } from "../rooms/palette.js";
import { fitsThing } from "../rooms/easy-parts.js";
import { gridOf, isCell } from "../rooms/model.js";
import { Art } from "../ui/art.js";
import { sfx } from "../ui/sfx.js";
import { toast } from "../ui/index.js";
import { IconPainter } from "./icon.js";
import { readySlots } from "./ready.js";
import { itemArt, itemRef } from "./pics.js";
import { OotIcons, isOotIcon, onOotIcons, ootIconName, useOotIcons } from "./oot.js";
import { ModelPick } from "../models/settings.js";
import { chooseModel } from "../models/picker.js";
import { USE_WORDS } from "./art.js";
import { asUse, AMOUNTS } from "../boss/items.js";
import { hearts, plural, useTables } from "../boss/common.js";
import { kit } from "../kit.js";
import { EzButton, EzHead, EzSection, Tiles, Toggle, WordSlider, arr, capital, lastRoomPtr, obj, roomOf, roomWords, slug,
         undoToast } from "../people/easy-ui.js";
import { putInRoom, spotOf } from "../people/easy.js";
import { sellWare } from "../people/easy-person.js";
import { pretty } from "../easy/words.js";

const ITEM = /^\/items\/(\d+)$/;
// (a slider that goes as far as each is of use: a blow round Link or on the ground never needs a shot's reach)
const reachMost = (use, most) => ({ smash: 300, swing: 400 }[use] || most);
const words4 = (v, lo, hi, list) => list[hi <= lo ? 0 : Math.min(list.length - 1, Math.floor(((v - lo) / (hi - lo)) *
  list.length))];
const POWERS = [["run", "Runs fast", "He runs half again as fast"], ["jump", "Jumps high", "A held A jumps higher"],
  ["safe_fall", "Falls safely", "He falls from any height unhurt"],
  ["hover", "Hovers", "Off a ledge, he stays up a while"], ["glide", "Glides", "He falls slowly, unhurt"]];
// What a blow is made of
const ELEMENTS = [["none", "Plain", "It only strikes", "item:nothing"],
  ["fire", "Fire", "It burns, and lights torches", "gi:arrow-fire"], ["ice", "Ice", "It freezes", "gi:arrow-ice"],
  ["light", "Light", "Strong against dark things", "gi:arrow-light"],
  ["stun", "Stuns", "It stops them for a while", "gi:nuts"]];
// The amounts' sliders: [least, most, step, words]
const AMOUNT = {
  heal: [4, 320, 4, (n) => `Gives back ${hearts(n)}`],
  magic: [6, 96, 6, (n) => (n < 24 ? "A little magic" : n < 48 ? "Half his magic" : n < 96 ? "All his magic" :
    "All of a big meter")],
  rupees: [1, 200, 1, (n) => plural(n, "Rupee")],
};

// A spot in a room for something laid there from the item's view: the free floor cell nearest the middle of a grid
// room, the middle of a box room (a step along for each thing already there)
function roomSpot(room) {
  const g = gridOf(room);
  if (g.rows) {
    const busy = new Set(arr(room.put).filter((x) => x && Array.isArray(x.cell)).map((x) => x.cell.join(",")));
    let best = null;
    for (let r = 0; r < g.rows; r++) {
      for (let c = 0; c < g.cols; c++) {
        if (!isCell(g.cells[r][c]) || busy.has(`${c},${r}`)) continue;
        const d = (c - g.cols / 2) ** 2 + (r - g.rows / 2) ** 2;
        if (!best || d < best[0]) best = [d, c, r];
      }
    }
    if (best) return { cell: [best[1], best[2]] };
  }
  const box = Array.isArray(room.box) ? room.box : [-200, -200, 200, 200];
  const n = arr(room.put).length;
  return { pos: [Math.round((box[0] + box[2]) / 2 + ((n % 5) - 2) * 40), typeof room.floor === "number" ? room.floor : 0,
                 Math.round((box[1] + box[3]) / 2)] };
}

// An item laid in a room, once (it's never there again once Link has it)
export function layItem(roomPtr, ref, where) {
  const it = obj(arr(obj(store.project).items).find((x) => x && (x.id === ref || x.name === ref)));
  const flag = freshName("flag", `${slug(it.name || ref, "item")}_taken`);
  return store.batch("lay it in the room", () => {
    store.set("/flags", [...arr(store.get("/flags")), flag]);
    return putInRoom(roomPtr, { kind: "item", item: ref, ...(where || roomSpot(obj(store.get(roomPtr)))), once: flag });
  });
}

// Every person in the project: [{ptr, t}]
function people(project) {
  const out = [];
  arr(project.scenes).forEach((s, si) => arr(obj(s).rooms).forEach((r, ri) => arr(obj(r).put).forEach((t, k) => {
    if (t && t.kind === "person") out.push({ ptr: `/scenes/${si}/rooms/${ri}/put/${k}`, t });
  })));
  return out;
}

// Where Link gets it, in words: [{words, go}]
function whereWords(project, ref) {
  const out = [];
  for (const u of usesOf("item", ref, project)) {
    const thing = (/^\/scenes\/\d+\/rooms\/\d+\/put\/\d+/.exec(u.ptr) || [])[0];
    const t = thing ? obj(get(project, thing)) : {};
    const open = (p) => () => {
      navigate(p);
      if (p === roomOf(thing)) select(thing);
      sfx("open");
    };
    if (u.role === "lies" && thing) out.push({ words: `It lies in ${roomWords(project, roomOf(thing))}`, go: open(roomOf(thing)) });
    else if (u.role === "holds" && thing) {
      out.push({ words: `A chest in ${roomWords(project, roomOf(thing))} holds it`, go: open(roomOf(thing)) });
    }
    else if (u.role === "sells" && thing) out.push({ words: `${pretty(t.name) || "Someone"} sells it`, go: open(thing) });
    else if (u.role === "gives") {
      const talk = (/^(\/talks\/[^/]+|\/scenes\/\d+\/rooms\/\d+\/put\/\d+\/talk)/.exec(u.ptr) || [])[0];
      out.push({ words: thing && t.name ? `${pretty(t.name)} gives it in a conversation` : "Someone gives it in a conversation",
                 go: talk ? open(talk) : null });
    } else if (u.role === "needs") out.push({ words: "Something waits for Link to have it", go: thing ? open(roomOf(thing)) : null });
  }
  return out;
}

function SellIt({ project, ref }) {
  const [open, setOpen] = useState(false);
  const all = people(project);
  return html`<div class="ch-pop-wrap">
    <${EzButton} art="item:sold" name="sell-it" disabled=${!all.length}
      title=${all.length ? "Choose who sells it" : "Put a person in a room first: they can sell it"}
      onClick=${() => setOpen(!open)}>Sell it in a shop<//>
    ${open ? html`<div class="ch-pop" data-opens-pop><p class="ch-pop-title">Who sells it?</p>
      <div class="ch-tiles small">${all.map((p) => html`<button type="button" class="ch-tile" data-person=${p.t.name}
        title=${`${pretty(p.t.name) || "This person"} sells it`} onClick=${() => {
          setOpen(false);
          sellWare(p.ptr, ref);
          sfx("place");
          toast(`${pretty(p.t.name) || "They"} sell${p.t.name ? "s" : ""} it now, for 20 Rupees.`);
        }}><${Art} name=${`look:${p.t.look || "man"}`} size=${44} /><span>${pretty(p.t.name) || "Someone"}</span>
        </button>`)}</div></div>` : null}
  </div>`;
}

export function ItemSimple({ ptr }) {
  useOotIcons();
  const project = useProject((p) => p);
  const t = useTables("items");
  const it = obj(get(project, ptr));
  const i = Number(ITEM.exec(ptr)[1]);
  const ref = itemRef(it);
  const use = it.use || "none";
  const set = (key, v, label) => store.set(join(ptr, key), v, label);
  const room = lastRoomPtr() || (arr(obj(arr(project.scenes)[0]).rooms).length ? "/scenes/0/rooms/0" : null);
  const back = room ? { label: "Back to " + roomWords(project, room), go: () => {
    navigate(room);
    sfx("open");
  } } : null;
  // its name: what the pause menu shows; its id keeps what it was called, so nothing that names it loses it
  const rename = (v) => store.batch("name it", () => {
    if (!it.id && it.name) set("id", it.name);
    set("name", v);
  });
  const pickUse = (k) => {
    const next = asUse(it, k, t, project);
    if (k === "flag") {
      const flag = freshName("flag", `${slug(it.name, "item")}_used`);
      store.batch("make it make something happen", () => {
        store.set("/flags", [...arr(store.get("/flags")), flag]);
        store.set(ptr, { ...next, flag });
      });
    } else store.set(ptr, next, "change what it does");
  };
  const slider = (key, label, lim, ends, wordsOf, step = 1) => html`<${WordSlider} name=${key} label=${label}
    value=${typeof it[key] === "number" ? it[key] : lim[0]} min=${lim[1]} max=${lim[2]} step=${step} ends=${ends}
    words=${wordsOf} onChange=${(n) => set(key, n, `change ${label.toLowerCase()}`)} />`;
  const amount = AMOUNT[use];
  const shot = t && t.shot_uses.includes(use);
  const gets = whereWords(project, ref);
  const art = itemArt(project, itemRef(it));
  return html`<div class="ch ch-item" data-easy="item">
    <${EzHead} art=${art} name=${it.name || ""} placeholder="Its name" onName=${rename} back=${back}
      say=${`${USE_WORDS[use] ? USE_WORDS[use][1] : ""}.`} />
    <${EzSection} title="Its picture" name="picture" help="Paint it square by square. The pause menu shows it.">
      <div class="ch-icon"><${IconPainter} key=${ptr} value=${it.icon}
        onChange=${(icon) => set("icon", icon, "paint its picture")} /></div>
      ${isOotIcon(it.icon) ? html`<p class="ch-help">It's Ocarina of Time's ${ootIconName(it.icon)}: a player with both
        games sees it. Paint one to have your own.</p>` : null}
      <${OotIcons} value=${it.icon} onPick=${(icon) => set("icon", icon, "choose its picture")} />
    <//>
    <${EzSection} title="What it does" name="use" help="Link uses it from a C button.">
      ${t ? html`<${Tiles} label="What it does" value=${use} onPick=${pickUse}
        options=${t.uses.map((k) => ({ id: k, art: `use:${k}`, label: (USE_WORDS[k] || [k])[0], tip: (USE_WORDS[k] || [])[1] }))} />` :
        html`<p class="ch-help">Getting ready...</p>`}
      <div class="ch-sliders">
        ${amount ? slider("amount", "How much", [AMOUNTS[use], amount[0], amount[1]], ["A little", "A lot"], amount[3],
          amount[2]) : null}
        ${shot ? html`
          ${slider("damage", "How strong", t.damage, ["Weak", "Strong"], (n) => words4(n, t.damage[1], t.damage[2],
            ["Weak", "Fair", "Strong", "Mighty"]))}
          ${use === "smash" || use === "swing" ? null : slider("speed", "How fast it flies", t.speed, ["Slow", "Fast"], (n) => words4(n, t.speed[1], t.speed[2],
            ["Slow", "Steady", "Fast", "Very fast"]))}
          ${slider("reach", use === "smash" ? "How wide" : "How far it reaches", [t.reaches[use], t.reach[1], reachMost(use,
            t.reach[2])], ["Near", "Far"], (n) => words4(n, t.reach[1], reachMost(use, t.reach[2]),
            ["Close by", "A little way", "Far", "Very far"]), 10)}` : null}
        ${t && use === "guard" ? slider("seconds", "How long", t.seconds, ["A moment", "A minute"], (n) => plural(n, "second")) :
          null}
        ${t && use !== "none" && use !== "mask" ? slider("cost", "The magic it takes", t.cost, ["None", "A lot"], (n) => (n === 0 ?
          "None" : n < 12 ? "A little" : n < 48 ? `${plural(Math.floor(48 / n), "use")} of a full meter` : "All of a meter"),
          4) : null}
      </div>
      ${t && t.element_uses.includes(use) ? html`<p class="ch-help">What it's made of</p><${Tiles} label="What it's made of" value=${it.element || "none"}
        cls="small" options=${ELEMENTS.map(([k, w, tip, art]) => ({ id: k, art, label: w, tip }))}
        onPick=${(k) => (k === "none" ? store.remove(join(ptr, "element"), "make it plain") : set("element", k,
          "change what it's made of"))} />` : null}
      ${t && t.model_uses.includes(use) ? html`<div class="ch-row">${it.model ? html`<${ModelPick} ptr=${ptr} t=${it}
          title="What should fly?" /><${EzButton} name="no-model" onClick=${() => store.batch("make it a streak", () => {
            store.remove(join(ptr, "model"));
            for (const k of ["model_look", "model_size"]) if (it[k] !== undefined) store.remove(join(ptr, k));
          })}>Just a streak<//>` : html`<${EzButton} name="a-model" onClick=${async () => {
            const id = await chooseModel({ title: use === "smash" ? "What does he swing?" : "What should fly?" });
            if (id) set("model", id, "choose what flies");
          }}>${use === "smash" ? "Choose what he swings" : "Choose what flies"}<//>`}</div>
        ${it.model ? html`<${WordSlider} name="model-size" label="How big it is" min=${1} max=${16} step=${1}
          value=${Math.round((it.model_size || 1) * 4)} ends=${["Tiny", "Huge"]} words=${(n) => (n === 4 ? "The usual" :
            n < 4 ? "Smaller" : `${n / 4} times as big`)} onChange=${(n) => (n === 4 ? store.remove(join(ptr, "model_size"),
            "make it its usual size") : set("model_size", n / 4, "change its size"))} />` : null}` : null}
      ${use === "mask" ? html`<${Tiles} label="What it lets him do" value=${it.power || "run"} cls="small"
        options=${POWERS.map(([k, w, tip]) => ({ id: k, art: `power:${k}`, label: w, tip }))}
        onPick=${(k) => set("power", k, "change what it lets him do")} />` : null}
      ${use !== "none" && use !== "mask" ? html`<${Toggle} name="used-up" art="item:used-up" label="Used up when used"
        on=${!!it.consumed} tip="It's gone once Link uses it" onChange=${(on) => set("consumed", on,
          on ? "use it up" : "keep it")} />` : null}
    <//>
    <${EzSection} title="Where Link gets it" name="gets" help="Lay it in a room, have someone sell it, or click a chest and choose it there.">
      <div class="ch-gets">
        ${gets.length ? gets.map((g) => html`<div class="ch-get">${g.words}
          ${g.go ? html`<${EzButton} name="show-me" onClick=${g.go}>Show me<//>` : null}</div>`) :
          html`<p class="ch-help">Nowhere yet: Link can't get it.</p>`}
      </div>
      <div class="ch-row">
        ${room ? html`<${EzButton} art="item:lies" name="lay-it" kind="go"
          onClick=${() => {
            layItem(room, ref);
            sfx("place");
            undoToast(`It lies in ${roomWords(store.project, room)} now. Link picks it up once.`);
          }}>Lay it in ${roomWords(project, room)}<//>` : null}
        <${SellIt} project=${project} ref=${ref} />
      </div>
    <//>
  </div>`;
}

registerView({
  id: "easy.item",
  priority: 20,
  match: (ptr) => (isSimple() && ITEM.test(ptr) && obj(store.get(ptr)) === store.get(ptr) ? {} : null),
  component: ItemSimple,
});

// ------------------------------------------------------------------------------------------------ the palette
// The runtime's item slots (parts.items.tables): how many items a project can have
let slots = null;
if (typeof window !== "undefined") {
  kit.ready.then(() => kit.call("parts.items.tables")).then((t) => {
    slots = t.slots;
    readySlots(t.slots);
  }, () => {});
}

// One part for each of the project's items (registered again as the items change), and "New item"
let seen = null;
onOotIcons(() => {
  seen = null;
  syncParts();
});
function syncParts() {
  const project = store.project;
  const items = arr(project && project.items);
  if (items === seen) return;
  seen = items;
  items.forEach((it, i) => {
    const name = obj(it).name || "An item";
    registerPart({
      id: `item:${i}`, category: "items", label: name, art: itemArt(project, itemRef(obj(it))), order: i,
      tip: `${name}: Link picks it up here, once.`,
      shown: (p) => !!arr(p && p.items)[i],
      fits: fitsThing,
      place: (ctx) => layItem(ctx.ptr, itemRef(arr(store.project.items)[i]), spotOf(ctx)),
    });
  });
}
store.subscribe(syncParts);
syncParts();

registerPart({
  id: "item:new", category: "items", label: "New item", art: "item:new", order: 1000,
  tip: "Make an item of your own, put it here, and open it to paint it",
  fits: (ctx) => (slots !== null && arr(store.project.items).length >= slots ?
    "The project has all the items it can hold." : fitsThing(ctx)),
  place: (ctx) => {
    const items = arr(store.project.items);
    const names = new Set(items.map((x) => obj(x).name));
    let name = "New item";
    for (let n = 2; names.has(name); n++) name = `New item ${n}`;
    const ids = new Set(items.map((x) => itemRef(obj(x))));
    let id = "new_item";
    for (let n = 2; ids.has(id); n++) id = `new_item${n}`;
    const made = store.batch("make a new item", () => {
      store.set("/items", [...arr(store.get("/items")), { id, name, use: "none" }]);
      return layItem(ctx.ptr, id, spotOf(ctx));
    });
    setTimeout(() => navigate(`/items/${items.length}`), 0);
    return made;
  },
});
