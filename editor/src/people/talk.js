// The talk's view: one of the project's talks (/talks/NAME), or a person's or a sign's own (/scenes/S/rooms/R/put/K/
// talk). The talk read from the top as a tree (talkops.layout): each line Link reads, in the game's own box and
// colours, written in place with its preview (MessageEditor); a question's choices, each with the lines it leads to;
// a flag's branch (while it's set, while it isn't); what the talk does on its way (flags set and cleared, Rupees and
// items given, Rupees taken); where it ends. Lines and branches are added wherever the talk goes, moved past their
// neighbours and taken out, each change one step of the undo.
import { html, useState } from "../lib/html.js";
import { get, join, last } from "../lib/pointer.js";
import { navigate } from "../nav.js";
import { useProblems } from "../checks.js";
import { store, useProject } from "../store.js";
import { NumberInput } from "../forms/index.js";
import { Button, Icon, Menu, toast } from "../ui/index.js";
import { BUTTONS, COLORS } from "../text/layout.js";
import { TEXT_RGB } from "../text/preview.js";
import { FlagPick } from "./flags.js";
import { ItemPick, MessageText } from "./common.js";
import { END, choiceLines, getSlot, insertAt, kindOf, layout, reachable, removeNode, reorder, setChoiceLines, slots,
         swapItems } from "./talkops.js";
import { textOf } from "./words.js";

const arr = (v) => (Array.isArray(v) ? v : []);
const rgb = (c) => `rgb(${c[0]},${c[1]},${c[2]})`;
const INLINE = /^\/scenes\/(\d+)\/rooms\/(\d+)\/put\/(\d+)\/talk$/;
export const TALK_VIEW = /^\/talks\/([^/]+)$/;
export const OWN_TALK = INLINE;

// ------------------------------------------------------------------------------------------------- the box's words

// A message's words as the game shows them: its boxes, each line in its colours, Link's name and the buttons' marks
function boxWords(text) {
  return text.split(/\{break(?:-delayed:\d*)?\}/).map((box) => {
    const out = [];
    let color = 0, last = 0, m;
    const re = /\{([^{}]*)\}/g;
    const push = (s) => s && out.push(html`<span style=${{ color: rgb(TEXT_RGB[color] || TEXT_RGB[0]) }}>${s}</span>`);
    while ((m = re.exec(box))) {
      push(box.slice(last, m.index));
      last = re.lastIndex;
      const mark = m[1];
      if (COLORS.includes(mark)) color = COLORS.indexOf(mark);
      else if (mark === "/") color = 0;
      else if (mark === "name") push("Link");
      else if (BUTTONS.includes(mark)) out.push(html`<span class="pp-glyph">${mark}</span>`);
    }
    push(box.slice(last));
    return out;
  });
}

// The game's box with the message's words (`cut`: a stretch left out, the question's choices shown apart)
export function Bubble({ text, cut = null, small = false, empty = "(no words yet)" }) {
  let t = typeof text === "string" ? text : "";
  if (cut) t = t.slice(0, cut.start) + t.slice(cut.end);
  const boxes = boxWords(t.replace(/\n+$/, "")).filter((b, i) => b.length || i === 0);
  return html`<div class=${"pp-bubble" + (small ? " small" : "")}>${boxes.length && boxes[0].length ? boxes.map((b, i) =>
    html`<p key=${i}>${b}</p>`) : html`<p class="pp-none">${empty}</p>`}</div>`;
}

// ---------------------------------------------------------------------------------------------------- the view

// Who says a shared talk: [{ptr, words}]
function sayers(project, name) {
  const out = [];
  arr(project && project.scenes).forEach((s, si) => arr(s && s.rooms).forEach((r, ri) => arr(r && r.put).forEach(
    (t, k) => {
      if (t && (t.kind === "person" || t.kind === "sign") && t.talk === name) {
        out.push({ ptr: `/scenes/${si}/rooms/${ri}/put/${k}`, si, words: `${t.name || (t.kind === "sign" ? "a sign" :
          "a person")} (${s.name || "scene " + (si + 1)}, ${r.name || "room " + (ri + 1)})` });
      }
    })));
  return out;
}

const NEW = [
  ["say", "A line", "A box of words Link reads"],
  ["ask", "A question", "A box ending in two choices, each going its own way"],
  ["if", "A flag branch", "One way while a flag is set, another while it isn't"],
  ["pay", "Link pays Rupees", "Takes Rupees: one way if he has them, another if he's short"],
  ["give", "Give an item", "Link gets an item and holds it up"],
  ["rupees", "Give Rupees", "Rupees added to Link's wallet"],
  ["heal", "Heal Link", "His hearts refilled"],
  ["set", "Set a flag", "A flag set as the talk passes"],
  ["clear", "Clear a flag", "A flag cleared as the talk passes"],
  ["shop", "Open the shop", "The counter: the shop's welcome and its stock (it ends the talk)"],
];
const KIND_WORDS = { say: "Says", ask: "Asks", if: "Checks a flag", pay: "Takes Rupees", give: "Gives an item",
                     rupees: "Gives Rupees", heal: "Heals Link", set: "Sets a flag", clear: "Clears a flag",
                     shop: "Opens the shop" };

export function TalkView({ ptr }) {
  const nodes = useProject((p) => get(p, ptr));
  const project = useProject((p) => p);
  const [editing, setEditing] = useState(null);
  const [lit, setLit] = useState(null);
  const own = INLINE.exec(ptr);
  const name = own ? null : last(ptr);
  const who = own ? get(project, ptr.slice(0, -5)) || {} : null;
  const said = own ? [] : sayers(project, name);
  const si = own ? +own[1] : said.length && said.every((s) => s.si === said[0].si) ? said[0].si : -1;
  const base = ((own ? who.name || who.kind || "talk" : name) || "talk").replace(/\W+/g, "_");
  const list = arr(nodes);
  const lay = layout(list);

  const write = (next, label) => store.set(ptr, next, label);
  const freshMessage = (taken = []) => {
    const names = Object.keys((store.project && store.project.text) || {});
    for (let i = 1; ; i++) if (!names.includes(`${base}_${i}`) && !taken.includes(`${base}_${i}`)) return `${base}_${i}`;
  };
  const firstFlag = () => {
    const f = arr(store.project && store.project.flags)[0];
    return typeof f === "string" ? f : f && f.name;
  };
  const add = (where, kind) => {
    let node, msg = null, words = null, flag = null;
    if (kind === "say" || kind === "ask") {
      msg = freshMessage();
      words = kind === "say" ? "Hello!" : "Well?\n{two-choice}{green}Yes\nNo{/}";
      node = { [kind]: msg };
    } else if (kind === "if" || kind === "set" || kind === "clear") {
      // the project's first flag, or a new one named for the talk
      const f = firstFlag();
      if (!f) {
        const taken = arr(store.project && store.project.flags).map((x) => (typeof x === "string" ? x : x && x.name));
        for (let n = 1; !flag; n++) if (!taken.includes(`${base}_flag${n}`)) flag = `${base}_flag${n}`;
      }
      node = { [kind]: f || flag };
    } else if (kind === "give") {
      const it = arr(store.project && store.project.items).find((x) => x && (x.id || x.name));
      node = { give: it ? it.id || it.name : "GI_HEART_PIECE" };
    } else if (kind === "pay") node = { pay: 10 };
    else if (kind === "rupees") node = { rupees: 10 };
    else if (kind === "heal") node = { heal: "full" };
    else node = { shop: true };
    const label = "add " + (NEW.find(([k]) => k === kind) || [, kind])[1].toLowerCase() + " to the talk";
    let at = -1;
    store.batch(label, () => {
      if (msg) {
        if (!store.get("/text") || typeof store.get("/text") !== "object") store.set("/text", {});
        store.insert(join("/text", msg), words);
      }
      if (flag) {
        if (!Array.isArray(store.get("/flags"))) store.set("/flags", []);
        store.insert("/flags/-", flag);
      }
      const r = insertAt(arr(store.get(ptr)), where, node);
      at = r.index;
      write(r.nodes, label);
    });
    if (msg) setEditing(at);
  };
  const remove = (i, keep = null, words = "take a line out of the talk") => {
    const r = removeNode(list, i, keep);
    if (r.error) return toast(r.error, { kind: "error" });
    setEditing(null);
    write(r.nodes, words);
    return null;
  };
  const swap = (a, b) => {
    const r = swapItems(list, a, b);
    if (r.error) return toast(r.error, { kind: "error" });
    setEditing(null);
    write(r.nodes, "move a line of the talk");
    return null;
  };
  const show = (i) => {
    setLit(i);
    const el = document.querySelector(`.pp-talk [data-node="${i}"]`);
    if (el) el.scrollIntoView({ block: "center", behavior: "smooth" });
    setTimeout(() => setLit((v) => (v === i ? null : v)), 1600);
  };
  const ctx = { ptr, list, project, si, add, remove, swap, write, show, lit, editing, setEditing, base, lay };

  return html`<div class="pp-talk" data-ptr=${ptr}>
    <header class="pp-talk-head">
      <h2>${own ? html`${who.name || (who.kind === "sign" ? "The sign" : "This person")}'s own talk` :
        html`The talk <em>${name}</em>`}</h2>
      ${own ? html`<p>Said by <button type="button" class="linkish" onClick=${() => navigate(ptr.slice(0, -5))}>
        ${who.name || "them"}</button>. It's theirs alone; others can say it once it's one of the project's talks.</p>` :
        said.length ? html`<p>Said by ${said.map((s, i) => html`${i ? (i === said.length - 1 ? " and " : ", ") : ""}<button
          type="button" class="linkish" onClick=${() => navigate(s.ptr)}>${s.words}</button>`)}.</p>` :
        html`<p>No one says it yet: a person's talk picks it from the project's talks.</p>`}
      <p class="pp-help">Read it from the top: each box Link reads, the choices he makes and the flags the talk checks,
        down to where it ends.</p>
    </header>
    <${TalkProblems} ptr=${ptr} />
    ${list.length ? html`<${Chain} c=${lay.top} ctx=${ctx} top=${true} />` : html`<div class="pp-empty">
      <p>The talk has no lines.</p>
      <${Button} icon="plus" onClick=${() => add([{ from: -1, slot: null }], "say")}>Write its first line<//>
    </div>`}
    ${lay.loose.length ? html`<section class="pp-loose"><h3>Lines nothing leads to</h3>
      <p class="pp-help">The game never reaches these: lead a line to them, or take them out.</p>
      ${lay.loose.map((c) => html`<${Chain} key=${c.i} c=${c} ctx=${ctx} />`)}</section>` : null}
  </div>`;
}

function TalkProblems({ ptr }) {
  const problems = useProblems(ptr, true);
  return problems.length ? html`<ul class="pp-problems">${problems.map((d, i) => html`<li key=${i} class=${d.level}>
    <${Icon} name=${d.level === "error" ? "error" : "warn"} size=${13} /><span>${d.message}</span></li>`)}</ul>` : null;
}

// A chain of the talk: its items one under another, a place to add a line before each and after the last, and its
// end (the talk ends there, or it goes on below its branch)
function Chain({ c, ctx, top = false }) {
  const items = c.items;
  const lastNode = items.length ? items[items.length - 1] : null;
  const shop = lastNode && lastNode.type === "node" && kindOf(ctx.list[lastNode.i]) === "shop";
  return html`<ol class=${"pp-chain" + (top ? " pp-top" : "")}>
    ${items.map((it, j) => html`
      ${it.before && it.before.length ? html`<${AddHere} key=${"a" + j} where=${it.before} ctx=${ctx} />` : null}
      <${Item} key=${"i" + j} it=${it} ctx=${ctx} prev=${items[j - 1]} next=${items[j + 1]} />`)}
    ${c.end && c.end.length ? html`<${AddHere} where=${c.end} ctx=${ctx} last=${true} />` : null}
    ${c.stop ? html`<li class="pp-flow">Goes on below</li>` : shop ? null : c.end && c.end.length || !items.length ?
      html`<li class="pp-flow pp-end"><${Icon} name="x" size=${12} />The talk ends</li>` : null}
  </ol>`;
}

// The place between two lines where a new one goes
function AddHere({ where, ctx, last = false }) {
  const items = NEW.filter(([k]) => k !== "shop" || last).map(([k, label, hint]) => ({ id: "add-" + k, label, hint,
    onClick: () => ctx.add(where, k) }));
  return html`<li class="pp-add"><${Menu} icon="plus" label="" title="Add something to the talk here" items=${items} />
  </li>`;
}

function Item({ it, ctx, prev, next }) {
  if (it.type === "goto") {
    const n = ctx.list[it.i] || {};
    return html`<li class="pp-goto"><${Icon} name="up" size=${12} />Goes back to <button type="button" class="linkish"
      onClick=${() => ctx.show(it.i)}>${lineName(ctx, it.i, n)}</button>, above</li>`;
  }
  if (it.type === "broken") {
    return html`<li class="pp-goto bad"><${Icon} name="error" size=${12} />Goes to a line the talk hasn't</li>`;
  }
  return html`<${Node} it=${it} ctx=${ctx} prev=${prev} next=${next} />`;
}

const lineName = (ctx, i, n) => {
  const k = kindOf(n);
  if ((k === "say" || k === "ask") && ctx.project && ctx.project.text) {
    const w = textOf(ctx.project.text[n[k]]).replace(/\{name\}/g, "Link").replace(/\{[^{}]*\}/g, "").split("\n")[0];
    if (w) return `"${w.length > 40 ? w.slice(0, 38) + "..." : w}"`;
  }
  return typeof n.name === "string" ? n.name : `line ${i + 1}`;
};

// One node: a line, an action or a branch with its ways
function Node({ it, ctx, prev, next }) {
  const { list, ptr } = ctx;
  const i = it.i;
  const n = list[i] || {};
  const k = kindOf(n) || "say";
  const at = join(ptr, String(i));
  const problems = useProblems(at);
  const canUp = prev && (prev.type === "node" || prev.type === "branch");
  const canDown = next && (next.type === "node" || next.type === "branch");
  const branch = it.type === "branch";
  const delItems = branch ? [
    { id: "del-all", label: "Take it out, and its ways",
      hint: it.join === END ? "The talk ends where it was" : "The talk goes straight on below it",
      onClick: () => ctx.remove(i, null, "take a branch out of the talk") },
    ...it.branches.map((b) => ({ id: "keep-" + slotId(b.slot), label: `Keep only ${wayWords(ctx, n, b.slot, true)}`,
      hint: "Its lines stay where the branch was", onClick: () => ctx.remove(i, b.slot, "take a branch out of the talk") })),
  ] : null;
  return html`<li class=${"pp-node k-" + k + (branch ? " pp-branch" : "") + (ctx.lit === i ? " lit" : "") +
    (problems.some((d) => d.level === "error") ? " has-bad" : "")} data-node=${i} data-kind=${k} data-ptr=${at}>
    <div class="pp-node-head">
      <span class="pp-kind">${KIND_WORDS[k]}</span>
      <span class="pp-node-tools">
        ${canUp ? html`<${Button} small icon="up" title="Move it up, past the one above"
          onClick=${() => ctx.swap(prev, it)} data-act="up" />` : null}
        ${canDown ? html`<${Button} small icon="down" title="Move it down, past the one below"
          onClick=${() => ctx.swap(it, next)} data-act="down" />` : null}
        ${branch ? html`<span class="pp-del"><${Menu} icon="trash" label="" title="Take it out" items=${delItems} /></span>` :
          html`<${Button} small icon="trash" title="Take it out of the talk" data-act="delete"
            onClick=${() => ctx.remove(i)} />`}
      </span>
    </div>
    <${NodeBody} n=${n} k=${k} i=${i} ctx=${ctx} />
    ${problems.length ? html`<div class="pp-also bad">${problems.slice(0, 3).map((d) => d.message).join(" ")}</div>` : null}
    ${branch ? html`<div class="pp-ways">${it.branches.map((b) => html`<${Way} key=${slotId(b.slot)} n=${n} i=${i} b=${b}
      ctx=${ctx} />`)}
      ${k === "ask" ? html`<${ChoiceCount} n=${n} i=${i} ctx=${ctx} join=${it.join} />` : null}</div>` : null}
  </li>`;
}

const slotId = (s) => (Array.isArray(s) ? "choice" + s[1] : s);

// A way's words: "Some Rupees, please!" (a choice), "while it's set" (an if's then)
function wayWords(ctx, n, slot, short = false) {
  const k = kindOf(n);
  if (k === "ask") {
    const c = choiceLines(textOf(ctx.project && ctx.project.text && ctx.project.text[n.ask]));
    const w = c && c.lines[slot[1]] !== undefined ? c.lines[slot[1]] : `choice ${slot[1] + 1}`;
    return short ? `"${w}"` : w;
  }
  if (k === "if") return slot === "then" ? "while it's set" : "while it isn't";
  if (k === "pay") return slot === "then" ? "if he has them" : "if he's short";
  return slot;
}

// A branch's way: its head (a choice's words, written here; "while it's set") and the lines it leads to
function Way({ n, i, b, ctx }) {
  const k = kindOf(n);
  const id = slotId(b.slot);
  let head;
  if (k === "ask") {
    const name = n.ask;
    const text = textOf(ctx.project && ctx.project.text && ctx.project.text[name]);
    const c = choiceLines(text);
    const j = b.slot[1];
    head = html`<span>If Link answers</span>${c && j < c.lines.length ? html`<input class="in pp-choice"
      aria-label=${"choice " + (j + 1)} value=${c.lines[j]} onInput=${(e) => {
        const lines = c.lines.slice();
        lines[j] = e.currentTarget.value;
        const cur = store.get(join("/text", name));
        const t = setChoiceLines(textOf(cur), lines);
        store.set(join("/text", name), cur && typeof cur === "object" ? { ...cur, text: t } : t, "edit message " + name);
      }} />` : html`<em>choice ${j + 1}</em><span class="pp-also bad">its message has no line for it</span>`}`;
  } else head = html`<span>${k === "if" ? (b.slot === "then" ? "While it's set" : "While it isn't") :
    b.slot === "then" ? "If he has them" : "If he's short"}</span>`;
  return html`<div class="pp-way" data-slot=${id}>
    <div class="pp-way-head">${head}</div>
    <${Chain} c=${b} ctx=${ctx} />
  </div>`;
}

// A question's two or three choices: a third added (leading where the others meet again), or the third taken out
function ChoiceCount({ n, i, ctx, join: meet }) {
  const name = n.ask;
  const text = textOf(ctx.project && ctx.project.text && ctx.project.text[name]);
  const c = choiceLines(text);
  if (!c) {
    return html`<p class="pp-also bad">Its message has no choices' mark: write {two-choice} or {three-choice} before its
      last lines.</p>`;
  }
  const writeBoth = (lines, choices, label) => {
    const cur = store.get(join("/text", name));
    const t = setChoiceLines(textOf(cur), lines);
    const before = arr(store.get(ctx.ptr));
    const next = before.slice();
    next[i] = { ...next[i], choices };
    // what only the choice taken out led to goes with it
    const was = reachable(before), now = reachable(next);
    const keep = [...next.keys()].filter((x) => now.has(x) || !was.has(x));
    store.batch(label, () => {
      store.set(join("/text", name), cur && typeof cur === "object" ? { ...cur, text: t } : t, label);
      store.set(ctx.ptr, reorder(next, keep), label);
    });
  };
  const choices = slots(n).map((s) => getSlot(n, s));
  // the box's lines before its choices (a box holds four)
  const above = text.slice(0, c.start).split(/\{break(?:-delayed:\d*)?\}/).pop().split("\n").length - 1;
  if (c.n === 2 && above + 3 > 4) {
    return html`<p class="pp-sub">No room for a third choice: the box holds four lines, and the question takes
      ${above}. Shorten it to one line, or put a {break} before its last line.</p>`;
  }
  if (c.n === 2) {
    return html`<div class="pp-way-add"><${Button} small icon="plus" data-act="third-choice"
      title="A third choice, under the other two"
      onClick=${() => writeBoth([...c.lines, "Something else"], [...choices.slice(0, 2), meet === END ? "end" :
        (ctx.list[meet] && ctx.list[meet].name) || meet], "add a third choice")}>A third choice<//></div>`;
  }
  return html`<div class="pp-way-add"><${Button} small icon="x" data-act="drop-choice"
    title="Take the third choice out, and the lines only it leads to"
    onClick=${() => writeBoth(c.lines.slice(0, 2), choices.slice(0, 2), "take out the third choice")}>Only two choices<//>
  </div>`;
}

// What a node says or does, its fields in words
function NodeBody({ n, k, i, ctx }) {
  const at = join(ctx.ptr, String(i));
  const set = (key, v, label) => store.set(join(at, key), v, label);
  if (k === "say" || k === "ask") return html`<${Said} n=${n} k=${k} i=${i} ctx=${ctx} />`;
  if (k === "if") {
    return html`<div class="pp-node-line"><span>If</span><${FlagPick} value=${n.if} si=${ctx.si} self=${join(at, "if")} note=${false}
      allow=${ctx.si >= 0 ? ["p", "s", "c", "o", "r"] : ["p"]} label="the flag it checks"
      onChange=${(v) => v !== undefined && set("if", v, "change the flag the talk checks")} /><span>is set</span></div>`;
  }
  if (k === "set" || k === "clear") {
    return html`<div class="pp-node-line"><span>${k === "set" ? "Sets" : "Clears"}</span><${FlagPick} value=${n[k]} note=${false}
      si=${ctx.si} self=${join(at, k)} allow=${ctx.si >= 0 ? ["p", "s", "c", "o", "r"] : ["p"]} label="the flag"
      onChange=${(v) => v !== undefined && set(k, v, "change the flag the talk " + (k === "set" ? "sets" : "clears"))} />
    </div>`;
  }
  if (k === "give") {
    return html`<div class="pp-node-line"><span>Link gets</span><${ItemPick} value=${n.give} own=${true} give=${true}
      label="the item given" onChange=${(v) => set("give", v, "change the item the talk gives")} /></div>`;
  }
  if (k === "rupees" || k === "pay") {
    return html`<div class="pp-node-line"><span>${k === "pay" ? "Link pays" : "Link gets"}</span><${NumberInput} small
      value=${n[k]} s=${{ type: "integer", minimum: 1, maximum: 999 }} label="Rupees"
      onChange=${(v) => v !== undefined && set(k, v, k === "pay" ? "change what the talk takes" :
        "change the Rupees the talk gives")} /><span>Rupees</span></div>`;
  }
  if (k === "heal") return html`<${Heal} value=${n.heal} onChange=${(v) => set("heal", v, "change how much the talk heals")} />`;
  if (k === "shop") {
    return html`<div class="pp-node-line"><span>The counter opens: the shop's welcome, then its stock.</span></div>`;
  }
  return html`<div class="pp-node-line"><span>Something the talk can't read: see every field below.</span></div>`;
}

// Health given: all of it, or so many hearts (16 to a heart)
function Heal({ value, onChange }) {
  const full = value === "full" || value === undefined;
  return html`<div class="pp-node-line"><span>Refills</span>
    <select class="in" aria-label="how much" value=${full ? "full" : "some"}
      onChange=${(e) => onChange(e.currentTarget.value === "full" ? "full" : 48)}>
      <option value="full">all his hearts</option><option value="some">some hearts</option></select>
    ${full ? null : html`<${NumberInput} small value=${typeof value === "number" ? value / 16 : 3}
      s=${{ type: "number", minimum: 0.0625, maximum: 20 }} label="hearts"
      onChange=${(v) => v && onChange(Math.max(1, Math.min(320, Math.round(v * 16))))} /><span>hearts</span>`}
  </div>`;
}

// A line said (or a question asked): the box in the game's colours; written in place with its preview; its message
// picked or opened in the text's own view; what's done before the box shows
function Said({ n, k, i, ctx }) {
  const name = n[k];
  const at = join(ctx.ptr, String(i));
  const text = ctx.project && ctx.project.text ? ctx.project.text[name] : undefined;
  const has = typeof name === "string" && text !== undefined;
  const open = ctx.editing === i;
  const names = Object.keys((ctx.project && ctx.project.text) || {});
  const cut = k === "ask" ? choiceLines(textOf(text)) : null;
  return html`<div class="pp-said">
    <div class="pp-said-box" onClick=${() => has && !open && ctx.setEditing(i)} title=${has && !open ?
      "Write its words" : ""}>
      ${has ? html`<${Bubble} text=${textOf(text)} cut=${cut ? { start: cut.start, end: cut.end } : null} />` :
        html`<div class="pp-bubble"><p class="pp-none">${name === undefined ? "No message" :
          `No message named ${name}`}</p></div>`}
    </div>
    <div class="pp-said-tools">
      <select class=${"in" + (has ? "" : " bad")} aria-label="its message" value=${has ? name : ""}
        onChange=${(e) => e.currentTarget.value && store.set(join(at, k), e.currentTarget.value,
          "change the line's message")}>
        ${!has ? html`<option value="">${name === undefined ? "(choose a message)" : `${name} (no such message)`}
          </option>` : null}
        ${names.map((m) => html`<option value=${m}>${m}</option>`)}</select>
      ${has ? html`<${Button} small icon=${open ? "up" : "down"} data-act="edit"
        onClick=${() => ctx.setEditing(open ? null : i)}>${open ? "Done" : "Edit"}<//>
        <${Button} small icon="link" title="Show the message in the project's text" data-act="message"
          onClick=${() => navigate(join("/text", name))} />` : null}
    </div>
    ${has && open ? html`<${MessageText} name=${name} project=${ctx.project} scale=${1.5} />` : null}
    <${Doings} n=${n} at=${at} ctx=${ctx} />
  </div>`;
}

const DOES = [
  ["rupees", "Give Rupees"], ["give", "Give an item"], ["heal", "Heal Link"], ["set", "Set a flag"],
  ["clear", "Clear a flag"],
];

// What a line does as the talk reaches it, before its box: Rupees and items given, Link healed, flags set and cleared
function Doings({ n, at, ctx }) {
  const list = arr(n.do);
  const dptr = join(at, "do");
  const write = (next, label) => {
    if (next.length) store.set(dptr, next, label);
    else if (store.get(dptr) !== undefined) store.remove(dptr, label);
  };
  const change = (j, v, label) => write(list.map((a, x) => (x === j ? v : a)), label);
  const firstFlag = () => {
    const f = arr(ctx.project && ctx.project.flags)[0];
    return typeof f === "string" ? f : f && f.name;
  };
  const make = (kind) => {
    const it = arr(ctx.project && ctx.project.items).find((x) => x && (x.id || x.name));
    const v = kind === "rupees" ? { rupees: 10 } : kind === "give" ? { give: it ? it.id || it.name : "GI_HEART_PIECE" } :
      kind === "heal" ? { heal: "full" } : { [kind]: firstFlag() || { switch: 0 } };
    write([...list, v], "add to what the line does");
  };
  const allow = ctx.si >= 0 ? ["p", "s", "c", "o", "r"] : ["p"];
  return html`<div class="pp-does">
    ${list.map((a, j) => {
      const kind = ["rupees", "give", "heal", "set", "clear"].find((x) => a && x in a) || "set";
      let body;
      if (kind === "rupees") {
        body = html`<span>Gives</span><${NumberInput} small value=${a.rupees} s=${{ type: "integer", minimum: 1,
          maximum: 999 }} label="Rupees" onChange=${(v) => v && change(j, { rupees: v }, "change the Rupees given")} />
          <span>Rupees</span>`;
      } else if (kind === "give") {
        body = html`<span>Gives</span><${ItemPick} value=${a.give} own=${true} give=${true} label="the item"
          onChange=${(v) => change(j, { give: v }, "change the item given")} />`;
      } else if (kind === "heal") {
        body = html`<${Heal} value=${a.heal} onChange=${(v) => change(j, { heal: v }, "change the healing")} />`;
      } else {
        body = html`<span>${kind === "set" ? "Sets" : "Clears"}</span><${FlagPick} value=${a[kind]} si=${ctx.si} note=${false}
          allow=${allow} self=${join(dptr, String(j), kind)} label="the flag"
          onChange=${(v) => v !== undefined && change(j, { [kind]: v }, "change the flag")} />`;
      }
      return html`<div class="pp-do" key=${j} data-do=${kind}><${Icon} name="right" size=${12} />${body}
        <${Button} small icon="x" title="Don't do it" onClick=${() => write(list.filter((_, x) => x !== j),
          "take out what the line does")} /></div>`;
    })}
    <div class="pp-do-add"><${Menu} icon="plus" label=${list.length ? "And also" : "As it shows, also"}
      title="Something done as the talk reaches this line, before its box" items=${DOES.map(([kk, l]) => ({
        id: "do-" + kk, label: l, onClick: () => make(kk) }))} /></div>
  </div>`;
}
