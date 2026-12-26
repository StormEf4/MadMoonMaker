// A talk's nodes (people.schema.json's talk: a list, the first its start; a node's "next", "then", "else" and
// "choices" name another node by its "name" or its place in the list, "end" or none ending the talk), read as a tree
// and changed as one: pure functions of the list, each answering a new list (never the one it was given), so the
// view writes the answer through the store as one step.
//
//   layout(nodes)                 the talk read from the top: chains of lines, branches that join again below them
//                                 (a branch's join is its nearest post-dominator), a line reached again a "goto", and
//                                 the lines the start never reaches apart
//   insertAt(nodes, edges, node)  a node put where `edges` lead (each edge then leads to it, and it to what they led to)
//   removeNode(nodes, i)          a node taken out: a line's way in leads on to its next; a branch's to its join, and
//                                 what only it led to goes with it
//   swapItems(nodes, a, b)        two neighbours of a chain (lines, or branches with all they hold) change places
//   choiceLines(text), setChoiceLines(text, lines)   an ask's message's choices, read and written
//
// An edge is {from, slot}: from a node's index (-1: the talk's start) by its slot ("next", "then", "else", or
// ["choices", k]).

export const KINDS = ["say", "ask", "if", "give", "pay", "rupees", "heal", "set", "clear", "shop"];
export const END = -1;
const BROKEN = -2;
export const START = -1;

export const kindOf = (n) => (n && typeof n === "object" ? KINDS.find((k) => k in n) || null : null);

// Its slots, the ways on from it
export function slots(n) {
  const k = kindOf(n);
  if (k === "ask") return (Array.isArray(n.choices) ? n.choices : [null, null]).map((_, j) => ["choices", j]);
  if (k === "if" || k === "pay") return ["then", "else"];
  if (k === "shop") return [];
  return ["next"];
}
export const branching = (n) => ["ask", "if", "pay"].includes(kindOf(n));

export function getSlot(n, slot) {
  if (Array.isArray(slot)) return Array.isArray(n && n.choices) ? n.choices[slot[1]] : undefined;
  return n ? n[slot] : undefined;
}

// A node with a slot leading to ref (END: "end", or no "next" at all)
export function setSlot(n, slot, ref) {
  const out = { ...n };
  if (Array.isArray(slot)) {
    const ch = Array.isArray(n.choices) ? n.choices.slice() : [];
    ch[slot[1]] = ref === undefined || ref === null ? "end" : ref;
    out.choices = ch;
  } else if (ref === undefined || ref === null || ref === "end") {
    if (slot === "next") delete out.next;
    else out[slot] = "end";
  } else out[slot] = ref;
  return out;
}

export function resolve(nodes, ref) {
  if (ref === undefined || ref === null || ref === "end") return END;
  if (typeof ref === "string") {
    const i = nodes.findIndex((n) => n && n.name === ref);
    return i === -1 ? BROKEN : i;
  }
  return Number.isInteger(ref) && ref >= 0 && ref < nodes.length ? ref : BROKEN;
}

// A way to name node i from elsewhere: its name, else its place
export const refOf = (nodes, i) => (i < 0 ? "end" : nodes[i] && typeof nodes[i].name === "string" &&
  nodes[i].name ? nodes[i].name : i);

export const succ = (nodes, i) => slots(nodes[i]).map((s) => resolve(nodes, getSlot(nodes[i], s)));

// Every edge in the talk: [{from, slot, to}] (the start's first)
export function edges(nodes) {
  const out = nodes.length ? [{ from: START, slot: null, to: 0 }] : [];
  nodes.forEach((n, i) => slots(n).forEach((s) => out.push({ from: i, slot: s, to: resolve(nodes, getSlot(n, s)) })));
  return out;
}

export function reachable(nodes) {
  const seen = new Set();
  const todo = nodes.length ? [0] : [];
  while (todo.length) {
    const i = todo.pop();
    if (i < 0 || seen.has(i)) continue;
    seen.add(i);
    todo.push(...succ(nodes, i));
  }
  return seen;
}

// Each node's nearest post-dominator (END when its ways never meet again before the end)
export function joins(nodes) {
  const n = nodes.length;
  const all = new Set([...Array(n).keys(), END]);
  const pdom = nodes.map(() => new Set(all));
  const of = (i) => (i < 0 ? new Set([END]) : pdom[i]);
  for (let changed = true, rounds = 0; changed && rounds < 4 * n + 8; rounds++) {
    changed = false;
    for (let i = n - 1; i >= 0; i--) {
      const ss = succ(nodes, i).map((s) => (s === BROKEN ? END : s));
      let meet = null;
      for (const s of ss.length ? ss : [END]) {
        const p = of(s);
        meet = meet === null ? new Set(p) : new Set([...meet].filter((x) => p.has(x)));
      }
      meet.add(i);
      if (meet.size !== pdom[i].size || [...meet].some((x) => !pdom[i].has(x))) {
        pdom[i] = meet;
        changed = true;
      }
    }
  }
  return nodes.map((_, i) => {
    const strict = [...pdom[i]].filter((x) => x !== i);
    if (strict.length === n + 1) return END;  // (a loop that never ends: no join)
    let best = END, size = Infinity;
    for (const c of strict) {
      const s = c === END ? 1 : pdom[c].size;
      if (c !== END && strict.every((x) => x === c || x === END || pdom[c].has(x)) && s < size) {
        best = c;
        size = s;
      }
    }
    return best;
  });
}

// The talk as the maker reads it. Item: {type: "node", i, before} | {type: "branch", i, before, join, members,
// branches: [{slot, items, end}]} | {type: "goto", i} | {type: "end"} | {type: "broken"}; a chain is {items, end}
// with end the edges after its last item (where a line added at its end goes). `before`: the edges into the item.
export function layout(nodes) {
  const list = Array.isArray(nodes) ? nodes : [];
  const jn = joins(list);
  const visited = new Set();
  const intoFrom = (members, target) => {
    // the edges from a set of nodes to `target`
    const out = [];
    for (const m of members) {
      for (const s of slots(list[m])) if (resolve(list, getSlot(list[m], s)) === target) out.push({ from: m, slot: s });
    }
    return out;
  };
  function chain(start, entry, stop) {
    const items = [];
    let at = start, before = entry;
    for (;;) {
      if (at === stop && stop !== END) return { items, end: before, stop: true };
      if (at === END) return { items, end: before };
      if (at === BROKEN) {
        items.push({ type: "broken", before });
        return { items, end: [] };
      }
      if (visited.has(at)) {
        items.push({ type: "goto", i: at, before });
        return { items, end: [] };
      }
      visited.add(at);
      const node = list[at];
      if (!branching(node)) {
        items.push({ type: "node", i: at, before });
        if (kindOf(node) === "shop") return { items, end: [], shop: true };
        before = [{ from: at, slot: "next" }];
        at = resolve(list, node ? node.next : undefined);
        continue;
      }
      const j = jn[at];
      const members = new Set([at]);
      const mark = new Set(visited);
      const branches = slots(node).map((s) => {
        const c = chain(resolve(list, getSlot(node, s)), [{ from: at, slot: s }], j === END ? stop : j);
        return { slot: s, ...c };
      });
      for (const v of visited) if (!mark.has(v)) members.add(v);
      items.push({ type: "branch", i: at, before, join: j, members, branches });
      if (j === END) return { items, end: [] };
      if (j === stop) return { items, end: intoFrom(members, j), stop: true };
      before = intoFrom(members, j);
      at = j;
    }
  }
  const top = chain(list.length ? 0 : END, [{ from: START, slot: null }], END);
  const loose = [];
  list.forEach((_, i) => {
    if (!visited.has(i)) loose.push({ i, ...chain(i, [], END) });
  });
  return { top, loose, joins: jn };
}

// The list with only the nodes `keep` (old indices, in their new order): its references renumbered, a reference to a
// node left out ending the talk there
export function reorder(nodes, keep) {
  const map = new Map(keep.map((old, i) => [old, i]));
  return keep.map((old) => {
    let n = nodes[old];
    for (const s of slots(n)) {
      const ref = getSlot(n, s);
      if (Number.isInteger(ref)) n = setSlot(n, s, map.has(ref) ? map.get(ref) : "end");
    }
    return n;
  });
}

// A name for a new node, none of the talk's
export function freshName(nodes, stem = "line") {
  const taken = new Set(nodes.map((n) => n && n.name));
  for (let i = 1; ; i++) if (!taken.has(stem + i)) return stem + i;
}

const pointAll = (nodes, list, ref) => {
  const out = nodes.slice();
  for (const e of list) if (e.from >= 0) out[e.from] = setSlot(out[e.from], e.slot, ref);
  return out;
};

// `node` put where `edges` lead: each of them leads to it, and its ways on lead where they led (a branch's every way;
// a shop's none). Its index in the answer: {nodes, index}
export function insertAt(nodes, where, node) {
  let list = nodes.slice();
  const target = where.length ? (where[0].from === START ? (list.length ? 0 : END) :
    resolve(list, getSlot(list[where[0].from], where[0].slot))) : END;
  let n = { ...node };
  if (typeof n.name !== "string" || !n.name) n.name = freshName(list);
  const atStart = where.some((e) => e.from === START);
  if (atStart) {
    // it becomes the start: put first, the others one on
    list = reorder([...list, null], [list.length, ...list.keys()]);
    list[0] = n;
    const t = target === END ? END : target + 1;
    for (const s of slots(n)) if (getSlot(n, s) === undefined) n = setSlot(n, s, refOf(list, t));
    list[0] = n;
    const moved = where.filter((e) => e.from !== START).map((e) => ({ ...e, from: e.from + 1 }));
    return { nodes: pointAll(list, moved, refOf(list, 0)), index: 0 };
  }
  for (const s of slots(n)) if (getSlot(n, s) === undefined) n = setSlot(n, s, refOf(list, target));
  list.push(n);
  return { nodes: pointAll(list, where, refOf(list, list.length - 1)), index: list.length - 1 };
}

// Node i taken out. A line: what led to it leads on to its next. A branch (an ask, an if, a pay): what led to it leads
// to its join (where its ways meet again; the end if they never do), or with `keep` (one of its slots) to that way's
// lines, and what only it led to goes too. A talk keeps a line: answers {nodes} or {error}
export function removeNode(nodes, i, keep = null) {
  const list = nodes.slice();
  const node = list[i];
  const jn = joins(list);
  const to = keep !== null ? resolve(list, getSlot(node, keep)) : branching(node) ? jn[i] :
    kindOf(node) === "shop" ? END : resolve(list, node && node.next);
  if (i === 0 && (to < 0 || to === i)) {
    return { error: "It's the talk's first line, and nothing comes after it: a talk needs a line to start with." };
  }
  const before = reachable(list);
  let out = list.map((n, k) => {
    if (k === i) return n;
    let m = n;
    for (const s of slots(n)) if (resolve(list, getSlot(n, s)) === i) m = setSlot(m, s, refOf(list, to));
    return m;
  });
  // the start moves to `to` when it's the start that goes
  let order = [...out.keys()].filter((k) => k !== i);
  if (i === 0) order = [to, ...order.filter((k) => k !== to)];
  const after = reachable(reorder(out, order));
  const kept = order.filter((k, at) => after.has(at) || !before.has(k));
  out = reorder(out, kept);
  return { nodes: out };
}

// The edges from a set of nodes into `target`
export function edgesInto(nodes, members, target) {
  const out = [];
  for (const m of members) {
    for (const s of slots(nodes[m])) if (resolve(nodes, getSlot(nodes[m], s)) === target) out.push({ from: m, slot: s });
  }
  return out;
}

// Two neighbours of one chain change places (items of layout(): lines, or branches with what they hold). `a` comes
// right before `b`; after, b comes first. Answers {nodes} or {error}
export function swapItems(nodes, a, b) {
  const list = nodes.slice();
  const head = (it) => it.i;
  const members = (it) => (it.type === "branch" ? [...it.members] : [it.i]);
  const ma = members(a), mb = members(b);
  const ha = head(a), hb = head(b);
  // b's way out: a line's next, a branch's join
  const tb = b.type === "branch" ? b.join : resolve(list, list[hb].next);
  if (b.type === "branch" && tb === END) return { error: "Every way through it ends the talk: nothing can come after it." };
  if (kindOf(list[hb]) === "shop") return { error: "The shop ends the talk: nothing can come after it." };
  const all = edges(list);
  const intoB = all.filter((e) => e.to === hb && !mb.includes(e.from));
  const exitsA = edgesInto(list, ma, hb);
  if (intoB.some((e) => !exitsA.some((x) => x.from === e.from && JSON.stringify(x.slot) === JSON.stringify(e.slot)))) {
    return { error: "Another part of the talk goes on with it: it can't move without changing that too." };
  }
  const entries = all.filter((e) => e.to === ha && !ma.includes(e.from));
  const exitsB = tb === END ? edgesInto(list, mb, END).filter((e) => e.from === hb) : edgesInto(list, mb, tb);
  let out = list.slice();
  const point = (es, target) => {
    for (const e of es) if (e.from >= 0) out[e.from] = setSlot(out[e.from], e.slot, refOf(list, target));
  };
  point(entries, hb);
  point(exitsB, ha);
  point(exitsA, tb);
  if (entries.some((e) => e.from === START)) out = reorder(out, [hb, ...[...out.keys()].filter((k) => k !== hb)]);
  return { nodes: out };
}

// An ask's message's choices: the last two or three lines of the box with its mark. {lines, n, box, start, end,
// prefix, suffix}: each line's words, its marks round the lines kept apart (a colour begun before the first, "{/}"
// after the last); null if the message has none
const MARK = /\{(two|three)-choice\}/;
export function choiceLines(text) {
  if (typeof text !== "string") return null;
  const m = MARK.exec(text);
  if (!m) return null;
  const n = m[1] === "two" ? 2 : 3;
  // the box: from the mark's box start to its end
  const breaks = /\{break(?:-delayed:\d*)?\}/g;
  let boxStart = 0, boxEnd = text.length, b;
  while ((b = breaks.exec(text))) {
    if (b.index < m.index) boxStart = b.index + b[0].length;
    else {
      boxEnd = b.index;
      break;
    }
  }
  const box = text.slice(boxStart, boxEnd);
  const rows = box.split("\n");
  const first = Math.max(0, rows.length - n);
  const words = rows.slice(first);
  const lead = /^((?:\{[^{}]*\})*)/.exec(words[0] || "")[1];
  const trail = /((?:\{[^{}]*\})*)$/.exec(words[words.length - 1] || "")[1];
  const lines = words.map((w, k) => {
    let s = w;
    if (k === 0 && lead) s = s.slice(lead.length);
    if (k === words.length - 1 && trail) s = s.slice(0, s.length - trail.length);
    return s;
  });
  const startAt = boxStart + rows.slice(0, first).reduce((t, r) => t + r.length + 1, 0);
  return { lines, n, start: startAt, end: boxEnd, prefix: lead, suffix: trail };
}

// The message with its choices' lines (two or three) written in place of the old ones, its mark made to match
export function setChoiceLines(text, lines) {
  const c = choiceLines(text);
  if (!c || lines.length < 2 || lines.length > 3) return text;
  let body = text.slice(0, c.start) + c.prefix + lines.join("\n") + c.suffix + text.slice(c.end);
  body = body.replace(MARK, lines.length === 2 ? "{two-choice}" : "{three-choice}");
  return body;
}
