// Flags, as the maker picks them: the project's own (by name) and a scene's own (its switch, chest and collectible
// flags by number, and a room's clear), each with what uses it in words, so a flag is chosen by what it does.
//
//   flagKey(v, plain)        a flag's key: "p:NAME", "s:N" (switch), "c:N" (chest), "o:N" (collectible), "r:N" (a
//                            room's clear); `plain` the kind a bare number is where it's read ("s" for a switch flag)
//   flagWords(v, plain, scene)  a flag in words ("switch flag 4", "flag lamp", "room arena's clear")
//   sceneUses(project, si)   every use of a flag in scene si: Map key -> [{ptr, who, role, sets}]
//   projectUses(project)     every use of each project flag, anywhere: Map "p:NAME" -> [...]
//   freeNumber(uses, kind, lo, hi)   the lowest number of a kind no one in the scene uses
//   FlagPick, NumberFlag     the pickers (below)
import { html, useMemo, useState } from "../lib/html.js";
import { join } from "../lib/pointer.js";
import { store, useProject } from "../store.js";
import { doneIt } from "../props/words.js";
import { thingNoun } from "./words.js";

const arr = (v) => (Array.isArray(v) ? v : []);
const KIND_OF = { switch: "s", chest: "c", collectible: "o", cleared: "r" };
const WORDS_OF = { s: "switch flag", c: "chest flag", o: "collectible flag" };

export function flagKey(v, plain = "s") {
  if (typeof v === "string" && v) return "p:" + v;
  if (typeof v === "number" && Number.isInteger(v)) return plain + ":" + v;
  if (v && typeof v === "object" && !Array.isArray(v)) {
    const k = Object.keys(v)[0];
    if (KIND_OF[k] && Number.isInteger(v[k])) return KIND_OF[k] + ":" + v[k];
  }
  return null;
}

export function keyWords(key, scene) {
  if (!key) return "no flag";
  const [k, rest] = [key.slice(0, 1), key.slice(2)];
  if (k === "p") return `flag ${rest}`;
  if (k === "r") {
    const room = arr(scene && scene.rooms)[+rest];
    return `room ${room && room.name ? room.name : +rest + 1}'s clear`;
  }
  return `${WORDS_OF[k]} ${rest}`;
}

export const flagWords = (v, plain = "s", scene = null) => keyWords(flagKey(v, plain), scene);

// The value a key writes back: a project flag's name, or {switch: n}..., or a bare number where `plain` says so
export function keyValue(key, plainKind = null) {
  const [k, rest] = [key.slice(0, 1), key.slice(2)];
  if (k === "p") return rest;
  if (plainKind === k) return +rest;
  const name = Object.keys(KIND_OF).find((n) => KIND_OF[n] === k);
  return { [name]: +rest };
}

// What a talk's nodes do with flags (an if asks one, a set or clear changes one, as its "do" may)
function talkUses(nodes, ptr, who, add) {
  arr(nodes).forEach((n, i) => {
    if (!n || typeof n !== "object") return;
    const at = join(ptr, i);
    if (n.if !== undefined) add(n.if, "s", join(at, "if"), who, "asks it in a talk");
    if (n.set !== undefined) add(n.set, "s", join(at, "set"), who, "sets it in a talk", true);
    if (n.clear !== undefined) add(n.clear, "s", join(at, "clear"), who, "clears it in a talk", true);
    arr(n.do).forEach((a, k) => {
      if (a && a.set !== undefined) add(a.set, "s", join(at, "do", k, "set"), who, "sets it in a talk", true);
      if (a && a.clear !== undefined) add(a.clear, "s", join(at, "do", k, "clear"), who, "clears it in a talk", true);
    });
  });
}

// What one of the game's own things does as each flag it may wait on is set
const PROP_WAITS = [["appears_on", "appears once it's set"], ["gone_on", "goes out once it's set"],
                    ["moves_on", "moves as it's set"], ["stops_on", "stops while it's set"]];
// Every use of a flag in a scene: its things (and the talks, hours and shops of its people), and its doors' locks
export function sceneUses(project, si) {
  const uses = new Map();
  const scene = arr(project && project.scenes)[si];
  if (!scene) return uses;
  const add = (v, plain, ptr, who, role, sets = false) => {
    const k = flagKey(v, plain);
    if (!k) return;
    if (!uses.has(k)) uses.set(k, []);
    uses.get(k).push({ ptr, who, role, sets });
  };
  const rooms = arr(scene.rooms);
  const roomName = (j) => (rooms[j] && rooms[j].name ? rooms[j].name : `room ${j + 1}`);
  rooms.forEach((r, j) => {
    arr(r && r.put).forEach((t, k) => {
      if (!t || typeof t !== "object") return;
      const p = `/scenes/${si}/rooms/${j}/put/${k}`;
      const who = `${thingNoun(t)} in ${roomName(j)}`;
      switch (t.kind) {
        case "switch":
          add(t.flag, "s", join(p, "flag"), who, t.mode === "toggle" ? "turns it on and off" : t.mode === "hold" ?
            "holds it set while pressed" : "sets it when pressed", true);
          break;
        case "chest":
          add(t.flag, "c", join(p, "flag"), who, "remembers it's opened", true);
          if (t.appear === "cleared") add({ cleared: j }, "r", join(p, "appear"), who, "appears when it's set");
          else if (t.appear !== undefined) add(t.appear, "s", join(p, "appear"), who, "appears when it's set");
          break;
        case "pot": case "crate": case "pickup":
          if (t.flag !== undefined) add(t.flag, "o", join(p, "flag"), who, "remembers it's taken", true);
          break;
        case "torch":
          if (t.lit === "by_switch") add(t.flag, "s", join(p, "flag"), who, "is lit while it's set");
          if (t.lit === "sets_switch") add(t.flag, "s", join(p, "flag"), who, "sets it once lit", true);
          break;
        case "block":
          if (t.gone_on !== undefined) add(t.gone_on, "s", join(p, "gone_on"), who, "is gone once it's set");
          if (t.appears_on !== undefined) add(t.appears_on, "s", join(p, "appears_on"), who, "appears once it's set");
          break;
        case "event": {
          const w = t.when && typeof t.when === "object" ? t.when : {};
          arr(w.flags).forEach((f, i) => add(f, "s", join(p, "when", "flags", i), who, "waits for it"));
          if (w.cleared === true) add({ cleared: j }, "r", join(p, "when", "cleared"), who, "waits for it");
          else if (typeof w.cleared === "string") {
            const at = rooms.findIndex((x) => x && x.name === w.cleared);
            if (at !== -1) add({ cleared: at }, "r", join(p, "when", "cleared"), who, "waits for it");
          }
          const th = t.then && typeof t.then === "object" ? t.then : {};
          if (th.set !== undefined) add(th.set, "s", join(p, "then", "set"), who, "sets it", true);
          if (th.clear !== undefined) add(th.clear, "s", join(p, "then", "clear"), who, "clears it", true);
          break;
        }
        case "thing":
          if (t.flag !== undefined) {
            add(t.flag, "s", join(p, "flag"), who, t.touch === "flag" ? "sets it when touched" : t.hit === "flag" ?
              "sets it when struck" : "sets it as it's taken", true);
          }
          if (t.need !== undefined) add(t.need, "s", join(p, "need"), who, "is shown while it's set");
          if (t.moves_on !== undefined) add(t.moves_on, "s", join(p, "moves_on"), who, "moves as it's set");
          break;
        case "creature":
          if (t.flag !== undefined) add(t.flag, "s", join(p, "flag"), who, "sets it once beaten", true);
          break;
        case "prop":
          if (t.sets !== undefined) add(t.sets, "s", join(p, "sets"), who, `sets it once ${doneIt(t)}`, true);
          for (const [k, role] of PROP_WAITS) if (t[k] !== undefined) add(t[k], "s", join(p, k), who, role);
          if (t.flag !== undefined) add(t.flag, "o", join(p, "flag"), who, "remembers it's taken", true);
          break;
        case "item":
          if (t.once !== undefined) add(t.once, "s", join(p, "once"), who, "is gone once it's set", true);
          break;
        case "person": case "sign":
          if (Array.isArray(t.talk)) talkUses(t.talk, join(p, "talk"), who, add);
          arr(t.hours).forEach((h, i) => h && h.when !== undefined &&
            add(h.when, "s", join(p, "hours", i, "when"), who, "is here only while it's set"));
          arr(t.shop && t.shop.items).forEach((it, i) => it && it.once !== undefined &&
            add(it.once, "s", join(p, "shop", "items", i, "once"), who, "sets it when it sells", true));
          break;
        default:
      }
    });
  });
  arr(scene.doors).forEach((d, i) => {
    if (!d || typeof d !== "object" || d.lock === undefined) return;
    const rs = arr(d.rooms).map((r) => (typeof r === "number" ? roomName(r) : String(r)));
    const who = `the ${d.kind === "boss" ? "boss door" : d.kind === "shutter" ? "shutter" : "door"} between ${rs[0]} ` +
      `and ${rs[1]}`;
    const p = `/scenes/${si}/doors/${i}/lock`;
    if (d.lock === "clear") {  // (barred from the room it faces, its second, until that room is cleared: scenekit's)
      const at = typeof d.rooms[1] === "number" ? d.rooms[1] : rooms.findIndex((x) => x && x.name === d.rooms[1]);
      if (at >= 0) add({ cleared: at }, "r", p, who, "opens when it's set");
    } else if (d.lock && typeof d.lock === "object" && "switch" in d.lock) {
      add({ switch: d.lock.switch }, "s", join(p, "switch"), who, "opens when it's set");
    } else if (d.lock && typeof d.lock === "object" && "key" in d.lock) {
      add({ switch: d.lock.key }, "s", join(p, "key"), who, "stays open once a key opens it", true);
    }
  });
  return uses;
}

// Every use of the project's own flags, anywhere: each scene's, the shared talks', the places' and the items'
export function projectUses(project) {
  const out = new Map();
  const add = (k, u) => {
    if (!out.has(k)) out.set(k, []);
    out.get(k).push(u);
  };
  arr(project && project.scenes).forEach((s, si) => {
    for (const [k, list] of sceneUses(project, si)) if (k.startsWith("p:")) list.forEach((u) => add(k, u));
  });
  const talks = project && project.talks && typeof project.talks === "object" ? project.talks : {};
  for (const [name, nodes] of Object.entries(talks)) {
    talkUses(nodes, join("/talks", name), `the talk ${name}`, (v, plain, ptr, who, role, sets) => {
      const k = flagKey(v, plain);
      if (k && k.startsWith("p:")) add(k, { ptr, who, role, sets });
    });
  }
  arr(project && project.places).forEach((pl, i) => {
    const w = pl && pl.when;
    if (w && typeof w.need === "string") add("p:" + w.need, { ptr: `/places/${i}/when/need`, who: `place ${i + 1}`,
                                                                role: "is there only while it's set" });
    if (w && typeof w.unless === "string") add("p:" + w.unless, { ptr: `/places/${i}/when/unless`,
                                                                    who: `place ${i + 1}`, role: "is gone while it's set" });
  });
  arr(project && project.items).forEach((it, i) => {
    if (it && it.use === "flag" && typeof it.flag === "string") {
      add("p:" + it.flag, { ptr: `/items/${i}/flag`, who: `the item ${it.name || it.id || i + 1}`,
                            role: "sets it when used", sets: true });
    }
  });
  return out;
}

// The project's flags: [{name, cycle}]
export function projectFlags(project) {
  return arr(project && project.flags).map((f) => (typeof f === "string" ? { name: f, cycle: false } :
    f && typeof f.name === "string" ? { name: f.name, cycle: !!f.cycle } : null)).filter(Boolean);
}

export function freeNumber(uses, kind, lo, hi, also = []) {
  for (let n = lo; n <= hi; n++) if (!uses.has(kind + ":" + n) && !also.includes(n)) return n;
  return null;
}

// What a flag does, in words: each use but the field's own ("the chest in switches appears when it's set")
export function usesWords(list, self) {
  return arr(list).filter((u) => u.ptr !== self).map((u) => `${u.who} ${u.role}`);
}

// The scene a pointer is in, and its uses (a hook: computed again when the scene or the project's flags change)
export function useSceneFlags(si) {
  const scene = useProject((p) => arr(p && p.scenes)[si]);
  const flags = useProject((p) => p && p.flags);
  const talks = useProject((p) => p && p.talks);
  const places = useProject((p) => p && p.places);
  const items = useProject((p) => p && p.items);
  return useMemo(() => {
    const p = store.project;
    const uses = sceneUses(p, si);
    for (const [k, list] of projectUses(p)) {
      const mine = uses.get(k) || [];
      uses.set(k, [...mine, ...list.filter((u) => !mine.some((m) => m.ptr === u.ptr))]);
    }
    return { scene, uses, flags: projectFlags(p) };
  }, [scene, flags, talks, places, items, si]);
}

const KIND_LABEL = { p: "The project's flags", s: "This scene's switch flags", c: "This scene's chest flags",
                     o: "This scene's collectible flags", r: "A room's clear" };
const RANGE = { s: [0, 127], c: [0, 31], o: [1, 127] };

// A flag picked from the project's flags or the scene's, each named with what it does, or a new one made on the spot
// (a project flag named here, or the scene's first free number). `allow`: the kinds the field takes ("p", "s", "c",
// "o", "r"); `plain`: the kind a bare number is, and written as one (a switch flag's field that keeps numbers); `self`:
// the field's own pointer (left out of "also"); `blank`: the words for none, when none is allowed
export function FlagPick({ value, onChange, si, allow = ["p", "s"], plain = null, self = "", blank = null,
                           label = "flag", note = true }) {
  const { scene, uses, flags } = useSceneFlags(si);
  const [naming, setNaming] = useState(null);
  const key = flagKey(value, plain || "s");
  const opts = [];
  const seen = new Set();
  const push = (k, words) => {
    if (seen.has(k)) return;
    seen.add(k);
    opts.push({ k, words });
  };
  if (allow.includes("p")) for (const f of flags) push("p:" + f.name, `${f.name} (${f.cycle ? "for the cycle" : "kept"})`);
  for (const kind of ["s", "c", "o"]) {
    if (!allow.includes(kind)) continue;
    const nums = [...uses.keys()].filter((k) => k.startsWith(kind + ":")).map((k) => +k.slice(2)).sort((a, b) => a - b);
    for (const n of nums) {
      const what = usesWords(uses.get(kind + ":" + n), null);
      push(`${kind}:${n}`, `${WORDS_OF[kind]} ${n}${what.length ? ": " + what[0] : ""}`);
    }
  }
  if (allow.includes("r")) {
    arr(scene && scene.rooms).forEach((r, j) => push("r:" + j, `room ${r && r.name ? r.name : j + 1} cleared`));
  }
  const known = key !== null && seen.has(key);
  const groups = ["p", "s", "c", "o", "r"].filter((g) => allow.includes(g)).map((g) => ({ g, list: opts.filter((o) =>
    o.k.startsWith(g + ":")) }));
  const free = {};
  for (const kind of ["s", "c", "o"]) if (allow.includes(kind)) free[kind] = freeNumber(uses, kind, ...RANGE[kind]);
  const pick = (k) => {
    if (k === "") return onChange(undefined);
    if (k === "new:p") return setNaming(fresh(flags.map((f) => f.name), "flag"));
    if (k.startsWith("new:")) {
      const kind = k.slice(4);
      return onChange(keyValue(`${kind}:${free[kind]}`, plain));
    }
    return onChange(keyValue(k, plain));
  };
  const make = (name, cycle) => {
    const n = name.trim();
    if (!/^[A-Za-z0-9_]+$/.test(n) || flags.some((f) => f.name === n)) return false;
    store.batch("new flag " + n, () => {
      if (!Array.isArray(store.get("/flags"))) store.set("/flags", []);
      store.insert("/flags/-", cycle ? { name: n, cycle: true } : n);
      onChange(n);
    });
    setNaming(null);
    return true;
  };
  const also = key ? usesWords(uses.get(key), self) : [];
  return html`<div class="pp-flag">
    <select class=${"in" + (key && !known ? " bad" : "")} aria-label=${label}
      value=${naming !== null ? "new:p" : key || ""}
      onChange=${(e) => pick(e.currentTarget.value)}>
      ${key === null ? html`<option value="">${blank || "(choose a flag)"}</option>` : blank ?
        html`<option value="">${blank}</option>` : null}
      ${key !== null && !known ? html`<option value=${key}>${keyWords(key, scene)}${key.startsWith("p:") ?
        " (not one of the project's flags)" : ""}</option>` : null}
      ${groups.map(({ g, list }) => (list.length ? html`<optgroup label=${KIND_LABEL[g]}>${list.map((o) =>
        html`<option value=${o.k}>${o.words}</option>`)}</optgroup>` : null))}
      <optgroup label="A new one">
        ${allow.includes("p") ? html`<option value="new:p">A new project flag...</option>` : null}
        ${["s", "c", "o"].filter((k) => allow.includes(k) && free[k] !== null).map((k) => html`<option
          value=${"new:" + k}>A new ${WORDS_OF[k]} (${free[k]}, free)</option>`)}
      </optgroup>
    </select>
    ${naming !== null ? html`<${NewFlag} name=${naming} onMake=${make} onCancel=${() => setNaming(null)} />` : null}
    ${note && also.length ? html`<div class="pp-also">${also.length === 1 ? "Also: " : "Also used: "}${also.join("; ")}
      </div>` : null}
  </div>`;
}

function NewFlag({ name, onMake, onCancel }) {
  const [text, setText] = useState(name);
  const [cycle, setCycle] = useState(false);
  const ok = /^[A-Za-z0-9_]+$/.test(text.trim());
  return html`<div class="pp-newflag">
    <input class=${"in" + (ok ? "" : " bad")} value=${text} aria-label="the new flag's name" autofocus
      onInput=${(e) => setText(e.currentTarget.value)}
      onKeyDown=${(e) => {
        if (e.key === "Enter") onMake(text, cycle);
        if (e.key === "Escape") onCancel();
      }} />
    <label class="check"><input type="checkbox" checked=${cycle} onChange=${(e) => setCycle(e.currentTarget.checked)} />
      <span>for the cycle only</span></label>
    <button type="button" class="btn btn-s btn-primary" disabled=${!ok} onClick=${() => onMake(text, cycle)}>Make it</button>
    <button type="button" class="btn btn-s" onClick=${onCancel}>Cancel</button>
    <div class="pp-hint">Letters, digits and _ . Kept through the Song of Time unless it's for the cycle only.</div>
  </div>`;
}

const fresh = (taken, stem) => {
  for (let i = 1; ; i++) if (!taken.includes(stem + i)) return stem + i;
};

// One of the scene's numbered flags of one kind (a chest's own, a pot's collectible): its number, the first free one a
// click away, and who else uses it; `optional`: none allowed (the words for none)
export function NumberFlag({ value, onChange, si, kind, self, optional = null, label }) {
  const { uses } = useSceneFlags(si);
  const v = value && typeof value === "object" ? Object.values(value)[0] : value;
  const [lo, hi] = RANGE[kind];
  const free = freeNumber(uses, kind, lo, hi);
  const also = typeof v === "number" ? usesWords(uses.get(kind + ":" + v), self) : [];
  const shared = also.length > 0;
  return html`<div class="pp-flag">
    <div class="pp-inline">
      ${optional !== null ? html`<select class="in" aria-label=${label + ": whether it has one"}
        value=${typeof v === "number" ? "yes" : "no"} onChange=${(e) => onChange(e.currentTarget.value === "yes" ?
          (free === null ? lo : free) : undefined)}>
        <option value="no">${optional}</option><option value="yes">${WORDS_OF[kind]}</option></select>` : null}
      ${typeof v === "number" || optional === null ? html`<input class=${"in num small" + (typeof v === "number" &&
        (v < lo || v > hi) ? " bad" : "")} inputmode="numeric" aria-label=${label} value=${typeof v === "number" ? v : ""}
        onInput=${(e) => {
          const n = Number(e.currentTarget.value);
          if (e.currentTarget.value.trim() !== "" && Number.isInteger(n)) onChange(n);
        }} />` : null}
      ${free !== null && v !== free && (typeof v === "number" || optional === null) ? html`<button type="button"
        class="linkish" onClick=${() => onChange(free)}>use ${free}, free</button>` : null}
    </div>
    ${shared ? html`<div class="pp-also warn">Shared with ${also.join("; ")}${kind === "c" ?
      ": opening one opens the other" : ""}</div>` : null}
  </div>`;
}

// The scene's first switch flag no one uses (0 if every one is taken)
export function freeSwitch(si, also = []) {
  const n = freeNumber(sceneUses(store.project, si), "s", 0, 127, also);
  return n === null ? 0 : n;
}
