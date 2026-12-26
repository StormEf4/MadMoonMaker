// The connections made and cut (EASY.md, rule 4): each one step of the undo, through the store. The editor picks the
// flags behind them and frees them again: a connection is the same switch flag set on the cause and on the effect; a
// room cleared is a chest's "appear" or bars' "clear" where the format has one, else a rule (an event) that waits on
// it; several causes into one effect is a rule that waits on all of them; a key locks a door with a key lock. Nothing
// here shows a number: the words are model.js's.
//
//   connect(si, cause, effect, {appears})   {ok, words} or {ok: false, why}
//   cut(si, link)                            the effect no longer waits on that cause; a rule left with nothing to
//                                            wait on goes, and one left waiting on one thing is folded away
//   deletePart(si, ptr)                      a thing taken out of its room with its connections cut first
//   freeSwitch(si, taken)                    the scene's first switch flag no one uses
import { join } from "../lib/pointer.js";
import { store } from "../store.js";
import { freeNumber, keyValue, sceneUses } from "../people/flags.js";
import * as g from "../map/geometry.js";
import { needOf, setsFlag, waitsKey } from "../props/table.js";
import { isGate, opening } from "../rooms/movers.js";
import { arr, effectWords, causeWords, endName, keyOf, linkWords, obj, readScene, roomIndex, roomName,
         switchNum } from "./model.js";

const SP = (si) => `/scenes/${si}`;

export function freeSwitch(si, taken = []) {
  const n = freeNumber(sceneUses(store.project, si), "s", 1, 126, taken);
  return n === null ? 126 : n;
}

// A value with keys set (undefined: taken out)
function patch(v, changes) {
  const out = { ...obj(v) };
  for (const [k, x] of Object.entries(changes)) {
    if (x === undefined) delete out[k];
    else out[k] = x;
  }
  return out;
}
const put = (ptr, changes) => store.set(ptr, patch(store.get(ptr), changes));

// Into a list at its end (made if it isn't there): the new item's pointer
function append(listPtr, value) {
  const list = store.get(listPtr);
  if (Array.isArray(list)) store.insert(join(listPtr, "-"), value);
  else store.set(listPtr, [value]);
  return join(listPtr, store.get(listPtr).length - 1);
}

// A spot in room ri for something unseen (a rule): a grid room's floor cell nearest its middle, a box room's middle
export function spotIn(si, ri, near = null) {
  const room = store.get(`${SP(si)}/rooms/${ri}`);
  const p = g.roomPlan(room, ri);
  if (!p) return { pos: [0, 0, 0] };
  const [mx, mz] = near || [(p.x0 + p.x1) / 2, (p.z0 + p.z1) / 2];
  if (p.boxed) return { pos: [Math.round(mx / 10) * 10, Math.round(p.base), Math.round(mz / 10) * 10] };
  let best = null, bd = Infinity;
  for (const c of p.cells.values()) {
    if (c.kind !== "floor" || c.water !== null || c.exit !== undefined) continue;
    const d = Math.hypot(p.xs[c.i] + p.cell / 2 - mx, p.zs[c.j] + p.cell / 2 - mz);
    if (d < bd) { bd = d; best = c; }
  }
  return best ? { cell: [best.i, best.j] } : { cell: [0, 0] };
}

// ------------------------------------------------------------------------------------------------- the effect's side

// The flag an effect waits on now (its key), or null
export function heardKey(m, effect) {
  const l = m.listen.find((x) => x.end.id === effect.id);
  return l ? l.key : null;
}

// Whether an effect can wait on a key itself (a switch flag always; a room's clear: a chest in it, a door on its wall)
function canHear(m, effect, key) {
  if (key.startsWith("s:")) {
    if (effect.type === "door") return effect.kind !== "boss";
    const t = obj(store.get(effect.ptr));
    return (["chest", "torch", "block", "thing"].includes(t.kind) && !(t.kind === "chest" && t.size === "ornate")) ||
      !!waitsKey(t);
  }
  if (key.startsWith("r:")) {
    const j = +key.slice(2);
    if (effect.type === "door") return effect.kind !== "boss" && effect.rooms.includes(j);
    const t = obj(store.get(effect.ptr));
    return t.kind === "chest" && t.size !== "ornate" && effect.ri === j;
  }
  if (key.startsWith("p:")) {  // (a project flag: only a light's "need" takes one)
    return effect.type === "thing" && obj(store.get(effect.ptr)).kind === "thing";
  }
  return false;
}

// The effect made to wait on `key` (canHear's): bars facing the room their cause is in, so they're barred from there
function hear(si, effect, key, { room = null, appears = false } = {}) {
  const scene = store.get(SP(si));
  if (effect.type === "door") {
    const d = obj(store.get(effect.ptr));
    const rs = arr(d.rooms).slice();
    const idx = rs.map((r) => roomIndex(scene, r));
    const faces = key.startsWith("r:") ? +key.slice(2) : room;
    const rooms = faces !== null && idx[0] === faces && idx[1] !== faces ? [rs[1], rs[0]] : rs;
    store.set(effect.ptr, patch(d, { kind: "shutter", rooms, wide: undefined, tall: undefined,
                                     lock: key.startsWith("r:") ? "clear" : { switch: +key.slice(2) } }));
    return;
  }
  const t = obj(store.get(effect.ptr));
  const value = key.startsWith("r:") ? "cleared" : key.startsWith("p:") ? key.slice(2) : { switch: +key.slice(2) };
  if (t.kind === "chest") put(effect.ptr, { appear: value });
  else if (t.kind === "torch") put(effect.ptr, { lit: "by_switch", flag: +key.slice(2) });
  else if (t.kind === "block") put(effect.ptr, appears ? { appears_on: +key.slice(2), gone_on: undefined } :
    { gone_on: +key.slice(2), appears_on: undefined });
  else if (t.kind === "thing") {  // (what goes along a path starts to, a gate or whatever goes on a flag goes, the rest
    if (t.moves_on !== undefined) put(effect.ptr, { moves_on: value });  // show up)
    else put(effect.ptr, t.model && t.motion === "path" ? { moves_on: value, moves: "starts" } : { need: value });
  } else if (waitsKey(t)) put(effect.ptr, waiting(t, value));
}

// One of the game's own things made to wait on a flag, or on none: one that can't do without waits on a flag nothing
// sets. (A hookshot post that waits is one that rises)
const waiting = (t, value) => ({ [waitsKey(t)]: value, ...(t.prop === "hookshot_post" ? { variant: value && "rises" } : {}) });
const waitsNot = (si, t) => (t.prop !== "hookshot_post" && needOf(t, waitsKey(t)) ?
  { [waitsKey(t)]: { switch: freeSwitch(si) } } : waiting(t, undefined));
// It does what it does from the start, or as what it's connected to happens
export function setWaits(si, ptr, waits) {
  const t = obj(store.get(ptr)), on = t[waitsKey(t)] ?? { switch: freeSwitch(si) };
  store.set(ptr, patch(t, waiting(t, waits ? on : undefined)), "change what happens to it");
}

// What a thing does as what it's connected to happens: "shown" (it's there from then on), one of its "moves", or null,
// nothing: it's there from the start. (Connected to nothing yet, it waits on a flag of its own that nothing sets)
const HAPPENS = { need: undefined, moves_on: undefined, moves: undefined, moves_by: undefined };
export function setMoves(si, ptr, how) {
  const t = obj(store.get(ptr)), on = t.moves_on ?? t.need ?? { switch: freeSwitch(si) }, bare = patch(t, HAPPENS);
  store.set(ptr, how === null ? bare : how === "shown" ? { ...bare, need: on } : opening({ ...bare, moves_on: on }, how),
            "change what happens to it");
}

// The effect no longer waits on anything: bars stay bars, open to Link; a chest is there from the start; a torch is
// lit; a platform moves from the start. A gate waits on a flag nothing sets: it's shut
function unhear(si, effect) {
  if (effect.type === "door") {
    const d = obj(store.get(effect.ptr));
    if (d.kind === "boss") return false;
    store.set(effect.ptr, patch(d, { lock: undefined }));
    return true;
  }
  const t = obj(store.get(effect.ptr));
  if (t.kind === "chest") put(effect.ptr, { appear: undefined, falls: undefined });
  else if (t.kind === "torch") put(effect.ptr, { lit: "lit", flag: undefined });
  else if (t.kind === "block") put(effect.ptr, { gone_on: undefined, appears_on: undefined });
  else if (t.kind === "thing") put(effect.ptr, isGate(t) ? { moves_on: { switch: freeSwitch(si) } } : HAPPENS);
  else if (waitsKey(t)) put(effect.ptr, waitsNot(si, t));
  return true;
}

// ------------------------------------------------------------------------------------------------- the cause's side

// The flag a cause sets (made one where it has none: a torch becomes one Link lights, setting it)
function causeKey(si, cause) {
  if (cause.type === "room") return "r:" + cause.ri;
  const ptr = cause.ptr;
  const t = obj(store.get(ptr));
  if (cause.type === "area" || t.kind === "event") {
    const th = obj(t.then);
    if (th.set !== undefined) return keyOfFlag(th.set);
    const n = freeSwitch(si);
    put(ptr, { then: { set: { switch: n } } });
    return "s:" + n;
  }
  if (t.kind === "switch") return "s:" + switchNum(t.flag);
  if (t.kind === "torch") {
    if (t.lit === "sets_switch" && switchNum(t.flag) !== null) return "s:" + switchNum(t.flag);
    const n = freeSwitch(si);
    put(ptr, { lit: "sets_switch", flag: n });
    return "s:" + n;
  }
  if (t.kind === "chest") return "c:" + (typeof t.flag === "object" ? obj(t.flag).chest : t.flag);
  if (t.kind === "thing" && t.touch === "flag" && t.flag !== undefined) return keyOfFlag(t.flag);
  if (setsFlag(t)) {
    if (switchNum(t.sets) !== null) return "s:" + switchNum(t.sets);
    const n = freeSwitch(si);
    put(ptr, { sets: { switch: n } });
    return "s:" + n;
  }
  return null;
}
const keyOfFlag = (v) => (typeof v === "string" ? "p:" + v : switchNum(v) !== null ? "s:" + switchNum(v) :
  v && typeof v === "object" && Number.isInteger(v.chest) ? "c:" + v.chest : null);

// A flag's key as a rule's condition writes it
const flagValue = (key) => (key.startsWith("p:") ? key.slice(2) : keyValue(key, null));

// A new rule in room ri waiting on all of `keys` (a room's clear among them is its "cleared"), setting a free switch
// flag: its pointer and that flag's key
function makeRule(si, ri, keys, near = null) {
  const scene = store.get(SP(si));
  const when = {};
  for (const k of keys) {
    if (k.startsWith("r:")) {
      const j = +k.slice(2);
      when.cleared = j === ri ? true : roomName(scene, j);
    } else (when.flags = when.flags || []).push(flagValue(k));
  }
  const n = freeSwitch(si);
  const ptr = append(`${SP(si)}/rooms/${ri}/put`, { kind: "event", ...spotIn(si, ri, near), when,
                                                       then: { set: { switch: n } } });
  return { ptr, out: "s:" + n };
}

// ------------------------------------------------------------------------------------------------- connect

export function connect(si, cause, effect, opts = {}) {
  const m0 = readScene(store.project, si);
  const here = cause.ri !== null && cause.ri !== undefined ? cause.ri : effect.ri;
  const words = `${endName(m0, cause, here)} to ${endName(m0, effect, here)}`;
  let answer = { ok: true };
  store.batch("connect " + words, () => {
    const kk = cause.type === "thing" ? keyOf(cause.value) : null;
    if (kk) {
      answer = lockWithKey(si, kk, effect);
      return;
    }
    const key = causeKey(si, cause);
    if (!key) {
      answer = { ok: false, why: "That can't make anything happen." };
      return;
    }
    const m = readScene(store.project, si);
    const eff = m.ends.get(effect.id) || effect;
    const had = heardKey(m, eff);
    if (had === key) {
      answer = { ok: true, already: true };
      return;
    }
    const opt = { room: cause.type === "room" ? cause.ri : cause.ri ?? null, appears: !!opts.appears };
    const heardFrom = had && (had.startsWith("r:") || (m.emit.get(had) || []).length);
    if (heardFrom) {
      answer = joinAll(si, m, cause, key, eff, had, opt);
      return;
    }
    if (canHear(m, eff, key)) {
      hear(si, eff, key, opt);
      return;
    }
    if (!canHear(m, eff, "s:0")) {
      answer = { ok: false, why: `${cap(endName(m, eff, here))} can't wait on that.` };
      return;
    }
    // through a rule: a room cleared elsewhere, a chest opened, a flag of the project's (one already waiting on it
    // alone is shared)
    const alone = m.rules.find((r) => r.sources.length === 1 && !r.areas.length && r.sources[0].key === key && r.out &&
      r.out.startsWith("s:") && !r.clears);
    const ri = cause.type === "room" ? cause.ri : cause.ri ?? (eff.ri ?? 0);
    const out = alone ? alone.out : makeRule(si, ri, [key]).out;
    hear(si, eff, out, opt);
  });
  if (answer.ok && !answer.already) {
    const m = readScene(store.project, si);
    const l = m.links.find((x) => x.from.id === cause.id && x.to.id === effect.id);
    answer.words = l ? linkWords(m, l, here) : `Connected ${words}.`;
  }
  return answer;
}

const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);

// Several causes into one effect: all of them. The rule it waits on takes one more condition where it's its own (and
// has room for one), else a new rule waits on what it waited on and on this
function joinAll(si, m, cause, key, eff, had, opt) {
  const from = (m.emit.get(had) || []).find((e) => e.rule);
  const rule = from && from.rule;
  const mine = m.listen.filter((l) => l.key === had).length === 1;
  if (rule && mine && !rule.any && !rule.clears) {
    const t = obj(store.get(rule.ptr));
    const when = { ...obj(t.when) };
    if (key.startsWith("r:")) {
      if (when.cleared !== undefined) return newJoin();
      const j = +key.slice(2);
      when.cleared = j === rule.ri ? true : roomName(m.scene, j);
    } else {
      const flags = arr(when.flags).slice();
      if (flags.length >= 4) return { ok: false, why: "A rule waits on four things at most." };
      flags.push(flagValue(key));
      when.flags = flags;
    }
    store.set(rule.ptr, { ...t, when });
    return { ok: true };
  }
  return newJoin();

  function newJoin() {
    const keys = [had, key];
    if (keys.filter((k) => k.startsWith("r:")).length > 1) return { ok: false, why: "A rule waits on one room cleared." };
    const ri = eff.type === "door" ? (eff.rooms[1] >= 0 ? eff.rooms[1] : eff.rooms[0]) : eff.ri;
    const { out } = makeRule(si, ri, keys, eff.spot);
    hear(si, eff, out, opt);
    return { ok: true };
  }
}

// A key opens a door: its lock a key lock (a small key's on a door or bars, the boss key's on the boss door), kept
// open by a free switch flag once it's opened
function lockWithKey(si, kind, effect) {
  if (effect.type !== "door") return { ok: false, why: "A key opens a door." };
  const d = obj(store.get(effect.ptr));
  if (kind === "small" && d.kind === "boss") return { ok: false, why: "The boss door opens with the boss key." };
  const lock = d.lock && typeof d.lock === "object" && "key" in d.lock ? d.lock : { key: freeSwitch(si) };
  const doorKind = kind === "boss" ? "boss" : d.kind === "shutter" ? "shutter" : "door";
  store.set(effect.ptr, patch(d, { kind: doorKind, lock, wide: undefined, tall: undefined }));
  return { ok: true };
}

// ------------------------------------------------------------------------------------------------- cut

export function cut(si, link) {
  const m = readScene(store.project, si);
  const here = link.from.ri ?? link.to.ri ?? null;
  const words = link.how === "key" ? `${endName(m, link.from, here)} from ${endName(m, link.to, here)}` :
    `${causeWords(m, link.from, here)} from ${effectWords(m, link.to, link.how, here)}`;
  let answer = { ok: true };
  store.batch("cut " + words, () => {
    const drop = [];
    answer = cutInner(si, link, drop);
    removeAll(drop);
  });
  return answer;
}

function cutInner(si, link, drop) {
  if (link.how === "key") {
    const d = obj(store.get(link.to.ptr));
    if (d.kind === "boss") return { ok: false, why: "The boss door is always locked: it opens with the boss key." };
    store.set(link.to.ptr, patch(d, { lock: undefined }));
    return { ok: true };
  }
  if (!link.rule) {
    unhear(si, link.to);
    freeCause(si, link.from);
    return { ok: true };
  }
  const rulePtr = link.rule;
  const t = obj(store.get(rulePtr));
  const when = { ...obj(t.when) };
  if (link.from.type === "area") {
    unhear(si, link.to);
    return { ok: true };
  }
  if (link.from.type === "room") delete when.cleared;
  else {
    const m = readScene(store.project, si);
    const keys = new Set([...m.emit.entries()].filter(([, es]) => es.some((e) => e.end.id === link.from.id))
      .map(([k]) => k));
    when.flags = arr(when.flags).filter((f) => !keys.has(keyOfFlag(f)));
    if (!when.flags.length) delete when.flags;
    if (when.any && arr(when.flags).length < 2) delete when.any;
  }
  const areas = [when.inside, when.beaten].filter(Array.isArray).length;
  const left = arr(when.flags).length + (when.cleared !== undefined ? 1 : 0) + areas;
  const m = readScene(store.project, si);
  const rule = m.rules.find((r) => r.ptr === rulePtr);
  const listeners = rule && rule.out ? m.listen.filter((l) => l.key === rule.out) : [];
  if (!left) {
    // nothing left to wait on: what waited on it waits on nothing, and the rule goes
    for (const l of listeners) unhear(si, l.end);
    drop.push(rulePtr);
    return { ok: true };
  }
  store.set(rulePtr, { ...t, when });
  // one thing left: what waited on the rule waits on it directly, where it can, and the rule goes
  if (left === 1 && !areas && t.look === undefined && !t.every && rule && !rule.clears) {
    const only = arr(when.flags).length ? keyOfFlag(when.flags[0]) : "r:" + roomIndex(m.scene,
      when.cleared === true ? rule.ri : when.cleared);
    const m2 = readScene(store.project, si);
    const ends = listeners.map((l) => m2.ends.get(l.end.id) || l.end);
    if (only && ends.length && ends.every((e) => canHear(m2, e, only))) {
      for (const e of ends) hear(si, e, only, { room: rule.ri });
      drop.push(rulePtr);
    }
  }
  return { ok: true };
}

// An effect waits on a rule no more, the rule kept for what else waits on it (a rule nothing waits on any more goes,
// but a spot Link stands on, a part of its own). One step of the undo
export function cutWait(si, link) {
  const m = readScene(store.project, si);
  const here = link.to.ri ?? link.from.ri ?? null;
  store.batch("cut " + effectWords(m, link.to, link.how, here), () => {
    unhear(si, link.to);
    const rule = m.rules.find((r) => r.ptr === link.rule);
    const others = m.links.filter((x) => x.rule === link.rule && x.to.id !== link.to.id);
    if (rule && !others.length && !rule.areas.length) removeAll([link.rule]);
  });
  return { ok: true };
}

// A cause that no longer causes anything gives back what it took: a torch lit by Link that set a flag for no one, a thing
// of the game's own that needn't set one
function freeCause(si, cause) {
  if (cause.type !== "thing") return;
  const t = obj(store.get(cause.ptr)), lit = t.kind === "torch" && t.lit === "sets_switch";
  if (!lit && needOf(t, "sets") !== false) return;
  const m = readScene(store.project, si);
  const key = "s:" + switchNum(lit ? t.flag : t.sets);
  if (!m.listen.some((l) => l.key === key) && !m.rules.some((r) => r.sources.some((s) => s.key === key))) {
    put(cause.ptr, lit ? { lit: "unlit", flag: undefined } : { sets: undefined });
  }
}

// Things taken out of their lists, the last first (so each pointer still names what it named)
function removeAll(ptrs) {
  const uniq = [...new Set(ptrs)];
  uniq.sort((a, b) => {
    const pa = a.split("/"), pb = b.split("/");
    const head = (p) => p.slice(0, -1).join("/");
    if (head(pa) !== head(pb)) return head(pa) < head(pb) ? -1 : 1;
    return +pb[pb.length - 1] - +pa[pa.length - 1];
  });
  for (const p of uniq) if (store.get(p) !== undefined) store.remove(p);
}

// ------------------------------------------------------------------------------------------------- deleting a part

// A thing (or a door) taken out, its connections cut first: what it caused waits on nothing (or on the rest of a
// rule), and a rule that only fed it goes too. One step of the undo
export function deletePart(si, ptr, label) {
  const m = readScene(store.project, si);
  const end = m.ends.get(ptr);
  store.batch(label || "delete it", () => {
    const drop = [];
    if (end) {
      // a rule deleted: what waited on it waits on nothing
      if (end.type === "thing" && obj(end.value).kind === "event") {
        for (const l of m.links.filter((x) => x.rule === ptr)) unhear(si, l.to);
      }
      for (const l of m.links.filter((x) => x.from.id === ptr || (x.from.type === "area" && x.from.ptr === ptr))) {
        // (a key deleted leaves its door locked: the hint on the door offers a key in a chest)
        if (l.how !== "key") cutInner(si, l, drop);
      }
      // a rule that waited for it and fed nothing else
      for (const l of m.links.filter((x) => x.to.id === ptr && x.rule)) {
        const others = m.links.filter((x) => x.rule === l.rule && x.to.id !== ptr);
        const rule = m.rules.find((r) => r.ptr === l.rule);
        if (!others.length && rule && !rule.areas.length) drop.push(l.rule);
      }
    }
    drop.push(ptr);
    removeAll(drop);
  });
}
