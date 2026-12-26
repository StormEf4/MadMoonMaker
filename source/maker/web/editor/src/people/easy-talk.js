// A conversation in simple mode (EASY.md; README.md, "Simple mode: characters"): one of the project's talks
// (/talks/NAME) or a person's or a sign's own, read from the top as the game's boxes (MessagePreview), each written in
// place with a click (BoxWriter). A "+" between two steps adds one, by its picture: Says, Asks (a question with two or
// three answers, each its own way), Gives (an item by its picture, or Rupees), Takes Rupees, Only if (a condition in
// words: "Link has the Lucky Charm", "the first time", "after the boss is beaten"), Remembers. No message, flag or line
// is named: the editor names what it makes (the person's name and the step's kind) and keeps the names free. The
// talk's tree and its changes are talkops.js's, as advanced mode's talk view uses them.
import { html, useState } from "../lib/html.js";
import { get, join } from "../lib/pointer.js";
import { manifest } from "../manifest.js";
import { navigate, select } from "../nav.js";
import { useProblems } from "../checks.js";
import { store, useProject } from "../store.js";
import { freshName } from "../refs.js";
import { sfx } from "../ui/sfx.js";
import { Art } from "../ui/art.js";
import { personArt } from "../models/catalog.js";
import { MessagePreview } from "../text/preview.js";
import { messageBox } from "../text/layout.js";
import { BoxWriter } from "../text/writer.js";
import { ItemChooser, ItemPic, itemLabel } from "../items/pics.js";
import { EzHead, arr, capital, obj, slug, undoToast } from "./easy-ui.js";
import { END, choiceLines, getSlot, insertAt, kindOf, layout, reachable, removeNode, reorder, setChoiceLines, slots,
         swapItems } from "./talkops.js";
import { andWords, conditions, flagKey, flagWords, rupeeWords, talkStory, whoSays } from "./story.js";
import { pretty } from "../easy/words.js";

const OWN = /^(\/scenes\/(\d+)\/rooms\/\d+\/put\/\d+)\/talk$/;
const textOf = (m) => (typeof m === "string" ? m : m && typeof m.text === "string" ? m.text : "");
const SCALE = [1.35, 1.0, 0.85];

const STEPS = [
  ["say", "Says", "talk:says", "A box of words"],
  ["ask", "Asks", "talk:asks", "A question with two or three answers, each going its own way"],
  ["give", "Gives", "talk:gives", "Link gets an item, or Rupees"],
  ["pay", "Takes Rupees", "talk:takes", "Link pays: one way if he has the Rupees, another if he's short"],
  ["if", "Only if", "talk:only-if", "One way if something has happened, another if it hasn't"],
  ["set", "Remembers", "talk:remembers", "Remembers this moment, for an Only if later"],
];
const HEAD = { say: ["Says", "talk:says"], ask: ["Asks", "talk:asks"], give: ["Gives", "talk:gives"],
               rupees: ["Gives", "talk:gives"], pay: ["Takes Rupees", "talk:takes"], if: ["Only if", "talk:only-if"],
               set: ["Remembers", "talk:remembers"], clear: ["Forgets", "talk:forgets"], heal: ["Heals", "talk:heals"],
               shop: ["Opens the shop", "talk:shop"] };

// The first item a talk gives: the project's own first, else a Piece of Heart
const firstGift = (project) => {
  const it = arr(project.items).find((x) => x && (x.id || x.name));
  return it ? it.id || it.name : "GI_HEART_PIECE";
};

const ICON_UP = html`<svg width="14" height="14" viewBox="0 0 16 16"><path d="M4 10l4-4 4 4" fill="none"
  stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>`;
const ICON_DOWN = html`<svg width="14" height="14" viewBox="0 0 16 16"><path d="M4 6l4 4 4-4" fill="none"
  stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>`;
const ICON_BIN = html`<svg width="14" height="14" viewBox="0 0 16 16"><path d="M3 4.5h10M6.5 4.5V3h3v1.5M4.5 4.5l.7 9
  h5.6l.7-9" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>`;

export function TalkSimple({ ptr }) {
  const project = useProject();
  const nodes = useProject((p) => get(p, ptr));
  const [editing, setEditing] = useState(null);
  const [open, setOpen] = useState(null);  // the "+" whose menu is open
  const [lit, setLit] = useState(null);
  const problems = useProblems(ptr, true).filter((d) => d.level === "error");
  const list = arr(nodes);
  const lay = layout(list);
  const own = OWN.exec(ptr);
  const who = whoSays(project, ptr);
  const thing = own ? obj(get(project, own[1])) : null;
  const firstSayer = who.ptrs[0] ? obj(get(project, who.ptrs[0])) : null;
  const sceneOf = (p) => +/^\/scenes\/(\d+)/.exec(p)[1];
  const si = own ? +own[2] : who.ptrs.length && who.ptrs.every((p) => sceneOf(p) === sceneOf(who.ptrs[0])) ?
    sceneOf(who.ptrs[0]) : -1;
  const base = slug(own ? thing.name || thing.kind : ptr.slice("/talks/".length), "talk");
  const shop = !!(own ? thing.shop : firstSayer && firstSayer.shop);
  const whoWords = andWords(who.names);

  const write = (next, label) => store.set(ptr, next, label);
  const freshMsg = (kind) => freshName("message", `${base}_${kind}`);
  const freshFlag = (stem) => freshName("flag", `${base}_${stem}`);
  const add = (where, kind, opt = {}) => {
    let node, msg = null, words = null, flag = null, then = null;
    if (kind === "say" || kind === "ask") {
      msg = freshMsg(kind === "say" ? "says" : "asks");
      words = kind === "say" ? "..." : "What do you say?\n{two-choice}{green}Yes\nNo{/}";
      node = { [kind]: msg };
    } else if (kind === "give") node = { give: firstGift(project) };
    else if (kind === "pay") node = { pay: 10 };
    else if (kind === "set") {
      flag = freshFlag("memory");
      node = { set: flag };
    } else if (kind === "if") {
      if (opt.first) {
        flag = freshFlag("met");
        node = { if: flag };
        then = { set: flag };
      } else node = { if: opt.flag };
    } else node = { shop: true };
    let at = -1;
    const label = "add a step to the conversation";
    store.batch(label, () => {
      if (msg) {
        if (!store.get("/text") || typeof store.get("/text") !== "object") store.set("/text", {});
        store.insert(join("/text", msg), words);
      }
      if (flag) {
        if (!Array.isArray(store.get("/flags"))) store.set("/flags", []);
        store.insert("/flags/-", flag);
      }
      let r = insertAt(arr(store.get(ptr)), where, node);
      at = r.index;
      if (then) r = { ...insertAt(r.nodes, [{ from: r.index, slot: "else" }], then), index: r.index };
      write(r.nodes, label);
    });
    setOpen(null);
    if (msg) setEditing(at);
    sfx("place");
  };
  const remove = (i, what) => {
    const r = removeNode(list, i);
    if (r.error) {
      undoToast("A conversation needs something to say first: change these words instead.");
      return;
    }
    setEditing(null);
    write(r.nodes, "take a step out of the conversation");
    sfx("erase");
    undoToast(`${what} is taken out.`);
  };
  const swap = (a, b) => {
    const r = swapItems(list, a, b);
    if (r.error) {
      undoToast("That step can't move past the other: something else leads to it.");
      return;
    }
    setEditing(null);
    write(r.nodes, "move a step of the conversation");
    sfx("pick");
  };
  const show = (i) => {
    setLit(i);
    const el = document.querySelector(`.ch-talk [data-node="${i}"]`);
    if (el) el.scrollIntoView({ block: "center", behavior: "smooth" });
    setTimeout(() => setLit((v) => (v === i ? null : v)), 1600);
  };
  const ctx = { ptr, list, project, si, add, remove, swap, write, show, lit, editing, setEditing, open, setOpen, shop,
                whoWords, base };
  const back = own ? { label: "Back to " + (pretty(thing.name) || (thing.kind === "sign" ? "the sign" : "them")),
                       go: () => {
                         navigate(own[1]);
                         sfx("open");
                       } } :
    who.ptrs.length ? { label: "Back to " + who.names[0], go: () => {
      navigate(who.ptrs[0]);
      sfx("open");
    } } : null;
  const art = own ? (thing.kind === "sign" ? "sign" : personArt(thing)) :
    firstSayer && firstSayer.kind === "person" ? personArt(firstSayer) : "talk:says";
  return html`<div class="ch ch-talk" data-ptr=${ptr} data-easy="talk">
    <${EzHead} art=${art} name=${`What ${whoWords} ${who.names.length > 1 ? "say" : "says"}`} back=${back}
      say=${`Read it from the top. Click a box to write in it, and + to add what happens next.${who.names.length > 1 ?
        ` ${whoWords} all say these words.` : ""}`} />
    ${problems.length ? html`<p class="bw-problems"><span>Something in this conversation stops the game from being
      made: advanced mode (in the top bar's menu) shows what.</span></p>` : null}
    <div class="ch-script">
      ${list.length ? html`<${Chain} c=${lay.top} ctx=${ctx} depth=${0} />` : html`<button type="button"
        class="ch-btn go" data-act="first-line" onClick=${() => add([{ from: -1, slot: null }], "say")}>
        <${Art} name="talk:says" size=${24} /><span>Write the first words</span></button>`}
      ${lay.loose.length ? html`<div class="ch-loose"><p class="ch-note">These are never reached: nothing leads to
        them.</p>${lay.loose.map((c) => html`<${Chain} key=${c.i} c=${c} ctx=${ctx} depth=${1} />`)}</div>` : null}
    </div>
  </div>`;
}

function Chain({ c, ctx, depth }) {
  const items = c.items;
  const lastIt = items.length ? items[items.length - 1] : null;
  const shopEnd = lastIt && lastIt.type === "node" && kindOf(ctx.list[lastIt.i]) === "shop";
  return html`<ol class="ch-thread">
    ${items.map((it, j) => html`
      ${it.before && it.before.length ? html`<li class="ch-join" key=${"a" + j}><${Adder} where=${it.before}
        ctx=${ctx} id=${"a" + it.i + ":" + j + ":" + depth} /></li>` : null}
      <li key=${"i" + j}><${Item} it=${it} ctx=${ctx} prev=${items[j - 1]} next=${items[j + 1]} depth=${depth} /></li>`)}
    ${c.end && c.end.length ? html`<li class="ch-join"><${Adder} where=${c.end} ctx=${ctx} last=${true}
      id=${"end:" + (lastIt ? lastIt.i : "s") + ":" + depth + ":" + JSON.stringify(c.end[0] || null)} /></li>` : null}
    ${c.stop ? null : shopEnd ? null : c.end && c.end.length || !items.length ? html`<li><span class="ch-done">
      <${Art} name="talk:end" size=${16} title="The end" />The conversation ends</span></li>` : null}
  </ol>`;
}

// The "+" between two steps, and its pictures
function Adder({ where, ctx, last = false, id }) {
  const [ifs, setIfs] = useState(false);
  const isOpen = ctx.open === id;
  const steps = STEPS.concat(last && ctx.shop ? [["shop", "Opens the shop", "talk:shop", "The counter: Link buys"]] :
    []);
  return html`<div class="ch-pop-wrap">
    <button type="button" class="ch-join-b" data-opens-pop aria-expanded=${isOpen} title="Add what happens next"
      data-add=${id} onClick=${() => {
        ctx.setOpen(isOpen ? null : id);
        setIfs(false);
      }}>+</button>
    ${isOpen ? html`<${Pop} onClose=${() => ctx.setOpen(null)}>
      ${ifs ? html`<${Conditions} ctx=${ctx} first=${true} onPick=${(o) => ctx.add(where, "if", o)} />` : html`
        <h4>What happens next?</h4>
        <div class="ch-tiles small">${steps.map(([k, label, art, tip]) => html`<button type="button" key=${k}
          class="ch-tile" data-step=${k} title=${tip} onClick=${() => (k === "if" ? setIfs(true) :
            ctx.add(where, k))}><${Art} name=${art} size=${36} /><span>${label}</span></button>`)}</div>`}
    <//>` : null}
  </div>`;
}

// A pop-up that closes when the maker clicks away or presses Escape
function Pop({ onClose, children, left = false }) {
  const ref = { current: null };
  const away = (e) => {
    if (ref.current && !ref.current.contains(e.target) && !e.target.closest("[data-opens-pop]")) onClose();
  };
  const esc = (e) => e.key === "Escape" && onClose();
  return html`<div class=${"ch-pop" + (left ? " left" : "")} ref=${(el) => {
    if (el && !ref.current) {
      ref.current = el;
      setTimeout(() => {
        document.addEventListener("pointerdown", away);
        document.addEventListener("keydown", esc);
      });
    } else if (!el && ref.current) {
      document.removeEventListener("pointerdown", away);
      document.removeEventListener("keydown", esc);
      ref.current = null;
    }
  }}>${children}</div>`;
}

// "Only if"'s choices: the first time, then what the project has that can happen, in words
function Conditions({ ctx, first, onPick }) {
  const list = conditions(ctx.project, ctx.si);
  const has = list.filter((c) => c.has);
  return html`<h4>Only if...</h4>
    <div class="ch-pop-list">
      ${first ? html`<button type="button" data-if="first" onClick=${() => onPick({ first: true })}>
        <${Art} name="talk:remembers" size=${28} /><span>The first time they talk<small>One way the first time, another
        every time after</small></span></button>` : null}
      ${has.map((c) => html`<button type="button" key=${"h" + flagKey(c.flag)} data-if=${"has:" + flagKey(c.flag)}
        onClick=${() => onPick({ flag: c.flag })}><${Art} name="talk:gives" size=${28} /><span>${c.has}<small>${
        capital(c.words)}</small></span></button>`)}
      ${list.map((c) => html`<button type="button" key=${flagKey(c.flag)} data-if=${flagKey(c.flag)}
        onClick=${() => onPick({ flag: c.flag })}><${Art} name="talk:only-if" size=${28} /><span>After ${c.words}
        </span></button>`)}
      ${!list.length && !first ? html`<p class="ch-note">Nothing in the project can happen yet: a boss, a switch, a
        gift or a shop's sale can.</p>` : null}
    </div>`;
}

function Item({ it, ctx, prev, next, depth }) {
  if (it.type === "goto") {
    return html`<span class="ch-goto">Then back to <button type="button" onClick=${() => ctx.show(it.i)}>${
      stepWords(ctx, it.i)}</button>, above</span>`;
  }
  if (it.type === "broken") return html`<span class="ch-goto">Then nowhere: a step is missing</span>`;
  return html`<${Step} it=${it} ctx=${ctx} prev=${prev} next=${next} depth=${depth} />`;
}

// A step in a few words (for "back to ...")
function stepWords(ctx, i) {
  const n = ctx.list[i] || {};
  const k = kindOf(n);
  if (k === "say" || k === "ask") {
    const w = textOf(obj(ctx.project.text)[n[k]]).replace(/\{name\}/g, "Link").replace(/\{[^{}]*\}/g, "")
      .split("\n")[0];
    if (w) return `"${w.length > 34 ? w.slice(0, 32) + "..." : w}"`;
  }
  return HEAD[k] ? HEAD[k][0].toLowerCase() : "a step";
}

function Step({ it, ctx, prev, next, depth }) {
  const i = it.i;
  const n = ctx.list[i] || {};
  const k = kindOf(n) || "say";
  const [word, art] = HEAD[k] || HEAD.say;
  const canUp = prev && (prev.type === "node" || prev.type === "branch");
  const canDown = next && (next.type === "node" || next.type === "branch");
  const what = k === "say" ? "The box" : k === "ask" ? "The question" : `The "${word}" step`;
  return html`<div class=${"ch-step k-" + k + (ctx.lit === i ? " lit" : "")} data-node=${i} data-kind=${k}>
    <div class="ch-step-head"><${Art} name=${art} size=${26} title=${word} /><span>${word}</span><span class="ch-grow" />
      <span class="ch-step-tools">
        ${canUp ? html`<button type="button" title="Move it up" aria-label="move it up" data-act="up"
          onClick=${() => ctx.swap(prev, it)}>${ICON_UP}</button>` : null}
        ${canDown ? html`<button type="button" title="Move it down" aria-label="move it down" data-act="down"
          onClick=${() => ctx.swap(it, next)}>${ICON_DOWN}</button>` : null}
        <button type="button" class="del" title="Take it out" aria-label="take it out" data-act="delete"
          onClick=${() => ctx.remove(i, what)}>${ICON_BIN}</button>
      </span></div>
    <${Body} n=${n} k=${k} i=${i} ctx=${ctx} depth=${depth} />
    ${it.type === "branch" ? html`<${Ways} it=${it} n=${n} k=${k} ctx=${ctx} depth=${depth} />` : null}
  </div>`;
}

const scaleAt = (depth) => SCALE[Math.min(depth, SCALE.length - 1)];

// What a step says or does
function Body({ n, k, i, ctx, depth }) {
  const at = join(ctx.ptr, String(i));
  if (k === "say" || k === "ask") return html`<${Said} n=${n} k=${k} i=${i} ctx=${ctx} depth=${depth} />`;
  if (k === "give" || k === "rupees") return html`<${Gift} n=${n} at=${at} ctx=${ctx} />`;
  if (k === "pay") {
    return html`<div class="ch-act">Link pays <${Amount} value=${n.pay} onChange=${(v) => store.set(join(at, "pay"), v,
      "change what Link pays")} /> Rupees</div>`;
  }
  if (k === "if") return html`<${Condition} n=${n} at=${at} ctx=${ctx} />`;
  if (k === "set") return html`<div class="ch-act">that ${talkStory(ctx.project, ctx.ptr, i).words}</div>`;
  if (k === "clear") return html`<div class="ch-act">that ${flagWords(ctx.project, n.clear, ctx.si).words}</div>`;
  if (k === "heal") {
    return html`<div class="ch-act">${n.heal === "full" || n.heal === undefined ? "all of Link's hearts" :
      `${Math.round((n.heal / 16) * 10) / 10} hearts`}</div>`;
  }
  if (k === "shop") return html`<div class="ch-act">The counter opens: Link chooses what to buy.</div>`;
  return html`<div class="ch-act">Something only advanced mode shows.</div>`;
}

// A number of Rupees, stepped by fives
function Amount({ value, onChange }) {
  const v = typeof value === "number" ? value : 10;
  return html`<span class="ch-price">
    <button type="button" aria-label="fewer" onClick=${() => onChange(Math.max(1, v - 5))}>\u2212</button>
    <input type="number" min="1" max="999" value=${v} aria-label="Rupees" onChange=${(e) => onChange(Math.max(1,
      Math.min(999, Math.round(Number(e.currentTarget.value) || 1))))} />
    <button type="button" aria-label="more" onClick=${() => onChange(Math.min(999, v + 5))}>+</button></span>`;
}

// A gift: an item by its picture, or Rupees
function Gift({ n, at, ctx }) {
  const [choosing, setChoosing] = useState(false);
  const rupees = typeof n.rupees === "number";
  const keep = (o) => {
    const out = { ...o };
    for (const key of ["name", "next"]) if (n[key] !== undefined) out[key] = n[key];
    return out;
  };
  return html`<div class="ch-act">Link gets
    <span class="ch-pop-wrap"><button type="button" class="ch-pick" data-opens-pop data-act="gift"
      title="Choose what Link gets" onClick=${() => setChoosing(!choosing)}>${rupees ? html`<${Art} name="gi:rupee-green"
      size=${34} />` : html`<${ItemPic} project=${ctx.project} item=${n.give} size=${34} />`}<span>${rupees ?
      rupeeWords(n.rupees) : itemLabel(ctx.project, n.give)}</span></button>
      ${choosing ? html`<${ItemChooser} title="What does Link get?" onClose=${() => setChoosing(false)}
        onPick=${(ref) => {
          setChoosing(false);
          store.set(at, keep({ give: ref }), "change what Link gets");
        }}
        onRupees=${() => {
          setChoosing(false);
          store.set(at, keep({ rupees: 20 }), "Link gets Rupees");
        }} />` : null}</span>
    ${rupees ? html`<${Amount} value=${n.rupees} onChange=${(v) => store.set(join(at, "rupees"), v,
      "change the Rupees Link gets")} />` : null}
  </div>`;
}

// An "Only if": its condition in words, changed by a click
function Condition({ n, at, ctx }) {
  const [choosing, setChoosing] = useState(false);
  const w = flagWords(ctx.project, n.if, ctx.si);
  const has = conditions(ctx.project, ctx.si).find((c) => c.has && flagKey(c.flag) === flagKey(n.if));
  return html`<div class="ch-act"><span class="ch-pop-wrap"><button type="button" class="ch-pick" data-opens-pop
    data-act="condition" title="Choose what it waits on" onClick=${() => setChoosing(!choosing)}>
    <${Art} name=${has ? "talk:gives" : "talk:only-if"} size=${30} /><span>${has ? has.has : capital(w.words)}</span>
    </button>${choosing ? html`<${Pop} onClose=${() => setChoosing(false)}><${Conditions} ctx=${ctx} first=${false}
      onPick=${(o) => {
        setChoosing(false);
        store.set(join(at, "if"), o.flag, "change what it waits on");
        sfx("pick");
      }} /><//>` : null}</span></div>`;
}

// A box said (or a question asked): the game's box, written in place with a click; what's done before it shows
function Said({ n, k, i, ctx, depth }) {
  const name = n[k];
  const msg = obj(ctx.project.text)[name];
  const full = textOf(msg);
  const box = messageBox(ctx.project, name);
  const editing = ctx.editing === i;
  const writeText = (t) => {
    const cur = store.get(join("/text", name));
    store.set(join("/text", name), cur && typeof cur === "object" ? { ...cur, text: t } : t, "write " + name);
  };
  const c = k === "ask" ? choiceLines(full) : null;
  let head = full, onWrite = writeText;
  if (c) {
    head = full.slice(0, c.start).replace(/\n$/, "");
    const rest = full.slice(c.start);
    onWrite = (h) => writeText((h ? h + "\n" : "") + rest);
  }
  if (msg === undefined) {
    return html`<p class="ch-note">These words are missing: take this step out and add it again.</p>`;
  }
  return html`<div class="ch-said">
    <${Doings} n=${n} i=${i} ctx=${ctx} />
    ${editing ? html`<${BoxWriter} text=${head} full=${full} box=${box} manifest=${manifest} name=${name}
      scale=${scaleAt(depth)} autoFocus=${true} onChange=${onWrite} onDone=${() => ctx.setEditing(null)}
      label=${k === "ask" ? "the question" : "the words"} />` :
      html`<button type="button" class="ch-bubble" data-act="write" title="Write in it"
        onClick=${() => ctx.setEditing(i)}><${MessagePreview} text=${full} box=${box} manifest=${manifest}
        name=${name} scale=${scaleAt(depth)} /></button>`}
  </div>`;
}

// What a box's line does before it shows (Rupees or an item given, something remembered): each can be taken off
function Doings({ n, i, ctx }) {
  const list = arr(n.do);
  if (!list.length) return null;
  const dp = join(ctx.ptr, String(i), "do");
  const drop = (j) => {
    const next = list.filter((_, x) => x !== j);
    if (next.length) store.set(dp, next, "take off what a line does");
    else store.remove(dp, "take off what a line does");
    sfx("erase");
  };
  const words = (a) => (typeof a.rupees === "number" ? ["talk:gives", `Gives Link ${rupeeWords(a.rupees)}`] :
    typeof a.give === "string" ? ["talk:gives", `Gives Link ${itemLabel(ctx.project, a.give)}`] :
    a.set !== undefined ? ["talk:remembers", `Remembers that ${talkStory(ctx.project, ctx.ptr, i).words}`] :
    a.clear !== undefined ? ["talk:forgets", `Forgets that ${flagWords(ctx.project, a.clear, ctx.si).words}`] :
    ["talk:heals", "Heals Link"]);
  return html`<div class="ch-row" style=${{ justifyContent: "center" }}>${list.map((a, j) => {
    const [art, w] = words(obj(a));
    return html`<span class="ch-did" key=${j} data-do=${j}><${Art} name=${art} size=${22} title=${w} />${w}<button type="button"
      class="ch-x" title="Don't do it" aria-label="don't do it" onClick=${() => drop(j)}>\u00d7</button></span>`;
  })}</div>`;
}

// A branch's ways side by side: a question's answers, an Only if's two, a payment's two
function Ways({ it, n, k, ctx, depth }) {
  const ways = it.branches.slice();
  if (k === "if") ways.reverse();  // ("not yet" first: the first meeting reads first)
  const story = k === "if" ? flagWords(ctx.project, n.if, ctx.si) : null;
  const first = story && story.kind === "talked";
  return html`<div class="ch-ways">${ways.map((b) => html`<div class="ch-way" key=${JSON.stringify(b.slot)}
      data-slot=${Array.isArray(b.slot) ? "answer" + b.slot[1] : b.slot}>
      <${WayHead} b=${b} n=${n} k=${k} ctx=${ctx} first=${first} count=${ways.length} it=${it} />
      <${Chain} c=${b} ctx=${ctx} depth=${depth + 1} />
    </div>`)}
    ${k === "ask" && ways.length === 2 ? html`<${ThirdAnswer} n=${n} i=${it.i} ctx=${ctx} meet=${it.join} />` : null}
  </div>`;
}

function WayHead({ b, n, k, ctx, first, count, it }) {
  if (k === "ask") {
    const name = n.ask;
    const full = textOf(obj(ctx.project.text)[name]);
    const c = choiceLines(full);
    const j = b.slot[1];
    if (!c || j >= c.lines.length) return html`<span class="ch-way-head">An answer with no words</span>`;
    const set = (v) => {
      const lines = c.lines.slice();
      lines[j] = v;
      const cur = store.get(join("/text", name));
      const t = setChoiceLines(full, lines);
      store.set(join("/text", name), cur && typeof cur === "object" ? { ...cur, text: t } : t, "write " + name);
    };
    return html`<span class="ch-way-head" title="What Link answers"><span class="arrow">\u25b6</span>
      <input value=${c.lines[j]} aria-label=${"answer " + (j + 1)} data-answer=${j}
        onInput=${(e) => set(e.currentTarget.value)} />
      ${count === 3 && j === 2 ? html`<button type="button" class="ch-x" title="Take this answer out"
        aria-label="take this answer out" onClick=${() => answers(ctx, n, it.i, 2)}>\u00d7</button>` : null}</span>`;
  }
  const words = k === "if" ? (b.slot === "then" ? (first ? "After the first time" : "Yes") :
    (first ? "The first time" : "Not yet")) : b.slot === "then" ? "If Link has the Rupees" : "If he's short";
  return html`<span class="ch-way-head flag">${words}</span>`;
}

// A third answer (where the box has room), or the third taken out with what only it led to
function answers(ctx, n, i, drop = null, meet = END) {
  const name = n.ask;
  const full = textOf(obj(ctx.project.text)[name]);
  const c = choiceLines(full);
  if (!c) return;
  const before = arr(store.get(ctx.ptr));
  const next = before.slice();
  const choices = slots(n).map((s) => getSlot(n, s));
  let lines;
  if (drop === null) {
    lines = [...c.lines, "Something else"];
    next[i] = { ...next[i], choices: [...choices.slice(0, 2), meet === END ? "end" : (ctx.list[meet] &&
      ctx.list[meet].name) || meet] };
  } else {
    lines = c.lines.filter((_, j) => j !== drop);
    next[i] = { ...next[i], choices: choices.filter((_, j) => j !== drop) };
  }
  const was = reachable(before), now = reachable(next);
  const keep = [...next.keys()].filter((x) => now.has(x) || !was.has(x));
  const cur = store.get(join("/text", name));
  const t = setChoiceLines(full, lines);
  store.batch(drop === null ? "add a third answer" : "take out an answer", () => {
    store.set(join("/text", name), cur && typeof cur === "object" ? { ...cur, text: t } : t);
    store.set(ctx.ptr, reorder(next, keep));
  });
  sfx(drop === null ? "place" : "erase");
}

function ThirdAnswer({ n, i, ctx, meet }) {
  const full = textOf(obj(ctx.project.text)[n.ask]);
  const c = choiceLines(full);
  if (!c) return null;
  const above = full.slice(0, c.start).split(/\{break(?:-delayed:\d*)?\}/).pop().split("\n").length - 1;
  if (above + 3 > 4) return null;  // (a box holds four lines)
  return html`<button type="button" class="ch-card-add" style=${{ minHeight: "120px", width: "130px" }}
    data-act="third-answer" title="A third answer, under the other two" onClick=${() => answers(ctx, n, i, null,
      meet)}><b>+</b><span>Another answer</span></button>`;
}

export { select };
