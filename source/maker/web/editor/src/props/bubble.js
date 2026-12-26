// The settings of the game's own things in a part's bubble (wires/bubble.js), in plain choices: only what each has by the
// format's table (table.js), in one order for them all: which of its kinds it is, its size and its colour; how it goes
// along its path, or how far it's pushed; what's in it; how high it is; what makes it come, go or start; and what it
// sets off. The bubble gives its own Row, Choice, Links and DropRow, and `set` (its fields changed, one step of the undo).
import { html } from "../lib/html.js";
import { join } from "../lib/pointer.js";
import { store } from "../store.js";
import { toast } from "../ui/index.js";
import { sfx } from "../ui/sfx.js";
import { goesStraight, longer, pathFor } from "../rooms/paths.js";
import { hasPath, isHung, usualRaise } from "../rooms/spots.js";
import { cut, setWaits } from "../wires/connect.js";
import { causesFor } from "../wires/model.js";
import { Words } from "../wires/mover-body.js";
import { propArt } from "./looks.js";
import { freshFlags, hungAgain, pushesFree, standsFlat } from "./parts.js";
import { choiceOf, needOf, rowOf, setsFlag, waitsKey } from "./table.js";
import { askOf, choiceWords, doneIt, propAbout, waitsWords } from "./words.js";

const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);
const roomOf = ({ si, ri }) => store.get(`/scenes/${si}/rooms/${ri}`);

// ---------------------------------------------------------------------------------------------------------------------
// Which one: its kinds (as pictures, where they look different), its sizes and its colours

const PICTURED = new Set(["flower_lift", "spinning_flowers", "deku_flower", "boulder", "brown_boulder", "great_boulder", "web",
  "web_tent", "stone_block", "bushes", "tree", "shrub", "great_tree", "rupees", "gravestone", "glow", "wall_clock"]);
const SIZES = ["narrow", "short", "small", "medium", "wide", "large", "big", "long", "tall", "longest", "tallest"];
const SPEEDS = ["slow", "normal", "fast", "fastest"];
const inOrder = (list, order) => list.slice().sort((a, b) => order.indexOf(a) - order.indexOf(b));

function KindRow({ si, ri, ptr, t, set, Row, Choice }) {
  const kinds = rowOf(t).variant, now = choiceOf(t, "variant"), words = (id) => choiceWords(t.prop, "variant", id);
  const pick = (id) => {
    const variant = id === kinds[0] ? undefined : id;
    if (t.prop !== "web") return set({ variant }, "change which one it is");
    store.set(ptr, hungAgain(roomOf({ si, ri }), t, variant), "change how the web hangs");
    return sfx("pick");
  };
  if (!PICTURED.has(t.prop)) {
    return html`<${Row} label=${askOf(t.prop)}><${Words} label="which one" value=${now} onPick=${pick}
      options=${kinds.map((id) => [id, words(id).label, words(id).tip])} /><//>`;
  }
  const many = kinds.length > 3, options = kinds.map((id) => ({ id, art: propArt({ prop: t.prop, variant: id }), ...words(id) }));
  return html`<${Row} label=${askOf(t.prop)}><${Choice} label="which one" value=${now} options=${options} onPick=${pick}
      cols=${many ? Math.min(5, kinds.length) : undefined} size=${many ? 34 : 40} />
    ${many ? html`<div class="wb-holds"><b>${words(now).label}</b></div>` : null}<//>`;
}

const SizeRow = ({ t, set, Row }) => html`<${Row} label="How big"><${Words} label="how big it is" value=${choiceOf(t, "size")}
  options=${inOrder(rowOf(t).size, SIZES).map((id) => [id, choiceWords(t.prop, "size", id).label])}
  onPick=${(id) => set({ size: id === rowOf(t).size[0] ? undefined : id }, "change its size")} /><//>`;

const ColourRow = ({ t, set, Row, Choice }) => html`<${Row} label="Its colour"><${Choice} label="its colour" size=${34}
  value=${choiceOf(t, "colour")} options=${rowOf(t).colour.map((id) => ({ id, art: propArt({ ...t, colour: id }),
  label: choiceWords(t.prop, "colour", id).label }))} onPick=${(id) => set({ colour: id === rowOf(t).colour[0] ? undefined : id },
  "change its colour")} /><//>`;

// ---------------------------------------------------------------------------------------------------------------------
// Where it goes: along a path, or pushed

const RESTS = [[0, "Not at all"], [0.5, "A moment"], [1, "A second"], [3, "Three"]];
const WAYS = [{ id: "back", art: "path:back", label: "There and back" },
  { id: "round", art: "path:round", label: "Round", tip: "From its last stop on to where it began, round and round" },
  { id: "breaks", art: "hit:break", label: "It breaks", tip: "At its last stop: then another comes from where it began" }];

function PathRows({ si, ri, ptr, t, set, Row, Choice }) {
  const row = rowOf(t), going = hasPath(t), straight = goesStraight(t);
  const ways = WAYS.filter((w) => w.id === "back" || row[w.id]);
  const start = () => {
    const path = pathFor(roomOf({ si, ri }), t);
    if (path) set({ path }, "have it go along a path");
    else toast("It has nowhere to go from there: put it where there's more room", { kind: "bad" });
  };
  const more = () => {
    const path = longer(roomOf({ si, ri }), store.get(ptr));
    if (path) set({ path }, "add a stop to its path");
    else toast("There's no room for another stop past its last one", { kind: "bad" });
  };
  return html`
    ${row.path === "free" ? html`<${Row} label="It moves"><${Choice} label="whether it moves" value=${going ? "path" : "still"}
      options=${[{ id: "still", art: "motion:still", label: "It stays" }, { id: "path", art: "motion:path", label: "Along a path" }]}
      onPick=${(id) => (id === "path" ? start() : set({ path: undefined, round: undefined, wait: undefined, speed: undefined },
      "have it stay where it is"))} /><//>` : null}
    ${going ? html`<${Row} label="Its path">
      ${ways.length > 1 ? html`<${Choice} label="how it goes along it" value=${t.breaks ? "breaks" : t.round ? "round" : "back"}
        options=${ways} onPick=${(id) => set({ round: id === "round" ? true : undefined, breaks: id === "breaks" ? true :
        undefined }, "change how it goes")} />` : null}
      ${row.speed ? html`<${Words} label="how fast it goes" value=${choiceOf(t, "speed")} options=${inOrder(row.speed, SPEEDS)
        .map((id) => [id, choiceWords(t.prop, "speed", id).label])} onPick=${(id) => set({ speed: id === row.speed[0] ? undefined :
        id }, "change how fast it goes")} />` : null}
      <div class="wb-holds"><span class="wb-quiet">${straight ? "Drag its stop where it should go." :
        "Drag its numbered stops where it should go."}</span>${straight ? null : html`<button type="button" class="wb-more"
        data-stop-more title="One more stop after its last" onClick=${more}>Add a stop</button>`}</div><//>
      ${row.wait ? html`<${Row} label="It rests at each end"><${Words} label="how long it rests" value=${t.wait ?? 1}
        options=${RESTS} onPick=${(id) => set({ wait: id === 1 ? undefined : id }, "change how long it rests")} /><//>` : null}`
      : null}`;
}

// (how many squares there are free the way it's turned: past them it would go through a wall, or over a hole)
function PushRow({ m, si, ri, ptr, t, end, set, Row }) {
  const n = t.cells ?? 1, free = pushesFree(roomOf({ si, ri }), t);
  const put = (k) => {
    if (k > n && k > free) return toast("There's no more floor that way: turn it, or move it back", { kind: "bad" });
    if (k) return set({ cells: k, ...freshFlags(store.project, si, { ...t, cells: k }, t.sets === undefined ? ["sets"] : []) },
                      "change how far it's pushed");
    store.batch("have it stand still", () => {
      for (const l of m.links.filter((x) => x.from.id === end.id)) cut(si, l);
      store.set(ptr, { ...store.get(ptr), cells: 0 });
      store.remove(join(ptr, "sets"));
    });
    return sfx("pick");
  };
  return html`<${Row} label="Link pushes it home">
    <div class="wb-count"><button type="button" class="wb-btn" disabled=${n < 1} onClick=${() => put(n - 1)} title="One less"
      aria-label="one push less">−</button><b data-count=${n}>${n ? `${n} push${n === 1 ? "" : "es"}` : "It can't be pushed"}</b>
      <button type="button" class="wb-btn" disabled=${n >= 15} onClick=${() => put(n + 1)} title="One more" aria-label="one push more"
      >+</button></div>
    ${n ? html`<p class="wb-quiet">${n > free ? "It would go through a wall: turn it, or give it fewer." :
      "It goes the way it's turned: Turn it to change that."}</p>` : null}<//>`;
}

// ---------------------------------------------------------------------------------------------------------------------
// How high it is, and how long the chain it's on

const CHAINS = { hanging_mine: [[4, "Short"], [10, "Usual"], [20, "Long"]], sea_mine: [[3, "Short"], [6, "Usual"], [12, "Long"]] };
const ChainRow = ({ t, set, Row }) => html`<${Row} label="Its chain"><${Words} label="how long its chain is"
  value=${choiceOf(t, "chain")} options=${CHAINS[t.prop]} onPick=${(n) => set({ chain: n === rowOf(t).chain[2] ? undefined : n },
  "change its chain")} /><//>`;

const HIGH = new Set(["deku_lift", "wooden_lift", "flower_lift", "bean_lift", "falling_lift", "pirate_lift", "lens_platform",
  "hookshot_target", "rupees", "glow", "gulls", "butterflies", "sparkles"]);
const canRaise = (t) => HIGH.has(t.prop) || isHung(t) || rowOf(t).hangs !== undefined;
const RISE = 20;
function HighRow({ m, si, ri, t, set, Row }) {
  const usual = Math.round(usualRaise(roomOf({ si, ri }), t, !!m.scene.outdoor)), now = t.raise ?? usual;
  const own = standsFlat(t) || (Array.isArray(t.pos) && t.raise !== undefined && rowOf(t).hangs === undefined) ? 0 : usual;
  const by = Math.round(now - own);  // (one over a pit is level with its edge at 0)
  const put = (d) => {
    const next = now + d;
    set({ raise: next === usual && own === usual ? undefined : next }, d > 0 ? "raise it" : "lower it");
  };
  return html`<${Row} label="How high"><div class="wb-count" data-high=${by}>
    <button type="button" class="wb-btn" onClick=${() => put(-RISE)} title="A little lower" aria-label="lower">−</button>
    <b>${by ? `${Math.abs(by)} ${by > 0 ? "higher" : "lower"}` : "As usual"}</b>
    <button type="button" class="wb-btn" onClick=${() => put(RISE)} title="A little higher" aria-label="higher">+</button>
    </div><//>`;
}

// ---------------------------------------------------------------------------------------------------------------------
// What makes it come, go or start, and what it sets off

function WaitsRow({ m, si, ri, ptr, t, end, Row, Choice, Links }) {
  const key = waitsKey(t), words = waitsWords(t, key), waits = t[key] !== undefined;
  const mine = m.links.filter((l) => l.to.id === end.id), post = t.prop === "hookshot_post";
  const links = html`<${Links} m=${m} si=${si} ri=${ri} end=${end} to offer />
    ${mine.length || causesFor(m, end, ri).length ? null : html`<p class="wb-quiet">Nothing does yet: put a switch in this room,
      then Connect it to this.</p>`}`;
  if (needOf(t, key) && !post) return html`<${Row} label=${words.when.replace(/\.+$/, "")}>${links}<//>`;
  const pick = (id) => {
    store.batch("change when it does that", () => {
      if (id === "start") for (const l of mine) cut(si, l);
      setWaits(si, ptr, id === "when");
    });
    sfx("pick");
  };
  return html`<${Row} label=${words.ask}><${Choice} label="what happens to it" value=${waits ? "when" : "start"} onPick=${pick}
    options=${[{ id: "start", art: "start", label: words.start }, { id: "when", art: "wire:effect", label: words.when }]} />
    ${waits ? links : null}<//>`;
}

const SetsRow = ({ m, si, ri, t, end, Row, Links }) => html`<${Row} label=${cap("when " + doneIt(t))}>
  <${Links} m=${m} si=${si} ri=${ri} end=${end} from />
  ${m.links.some((l) => l.from.id === end.id) ? null : html`<p class="wb-quiet">Nothing yet: Connect it to bars, a gate, a chest,
    a torch or a platform.</p>`}<//>`;

export function PropBody({ DropRow, ...rows }) {
  const { t } = rows, row = rowOf(t), key = row && waitsKey(t);
  const waits = key && (key !== "moves_on" || !row.path || hasPath(t));  // (with nowhere to go there's nothing to start)
  if (!row) return html`<p class="wb-say">This maker doesn't know it: a newer one made this game.</p>`;
  return html`
    <p class="wb-quiet" data-about>${propAbout(t.prop)}.</p>
    ${row.variant && t.prop !== "hookshot_post" ? html`<${KindRow} ...${rows} />` : null}
    ${row.size ? html`<${SizeRow} ...${rows} />` : null}
    ${row.colour ? html`<${ColourRow} ...${rows} />` : null}
    ${row.path ? html`<${PathRows} ...${rows} />` : null}
    ${row.cells ? html`<${PushRow} ...${rows} />` : null}
    ${row.chain ? html`<${ChainRow} ...${rows} />` : null}
    ${row.drop && !(t.prop === "beehive" && t.variant === "bees") ? html`<${DropRow} ptr=${rows.ptr} t=${t} />` : null}
    ${canRaise(t) ? html`<${HighRow} ...${rows} />` : null}
    ${waits ? html`<${WaitsRow} ...${rows} />` : null}
    ${setsFlag(t) ? html`<${SetsRow} ...${rows} />` : null}`;
}
