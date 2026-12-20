// The schema form's fields: one Field per value, chosen by its schema (forms/schema.js). Objects (their fields in the
// format's order, the ones not set offered as "Add" chips), lists (add, remove, reorder; a kind chosen as a thing is
// added), groups by name (renamed in place), anyOf (the variant the value fits, and a switch), an allOf's kind (the
// fields of that kind; switching keeps those the new kind has), enums, numbers in their range, words with their
// pattern, and a picker for each of common.schema.json's kinds. Every field reads and writes its own pointer through
// the store and shows its own problems; data-ptr marks where a problem's click lands. A key the format doesn't know is
// shown as it is, with a warning, and never dropped.
import { html, useContext, useEffect, useState } from "../lib/html.js";
import { get, join, parent, under } from "../lib/pointer.js";
import { lists } from "../manifest.js";
import { useRouteState } from "../nav.js";
import { useProblems } from "../checks.js";
import { store, useProject } from "../store.js";
import { Badge, Button, Icon } from "../ui/index.js";
import { defaultFor, deref, objectShape, settle, typeOf, variantLabel } from "./schema.js";
import { Check, Combo, FormContext, NumberInput, ProblemList, Row, RowActions, Select, TextInput, words }
  from "./inputs.js";
import { PICKERS } from "./pickers.js";
import { renameKey } from "../refs.js";

const SUMMARY_KEYS = ["kind", "piece", "what", "name", "id", "card", "room", "say", "ask", "text"];

// A thing of a list in a few words: its kind and name where it has them, its first words otherwise
export function summary(v, whole = true) {
  if (v === null || v === undefined) return "";
  if (typeof v !== "object") return String(v);
  if (Array.isArray(v)) return v.length + (v.length === 1 ? " item" : " items");
  const bits = [];
  for (const k of SUMMARY_KEYS) {
    if ((typeof v[k] === "string" && v[k]) || typeof v[k] === "number") bits.push(String(v[k]));
    if (bits.length === 2) break;
  }
  if (typeof v.if === "string" && bits.length < 2) bits.push("if " + v.if);
  if (Array.isArray(v.cell)) bits.push(`cell ${v.cell.join(", ")}`);
  else if (Array.isArray(v.pos)) bits.push(`at ${v.pos.join(", ")}`);
  if (Array.isArray(v.rooms) && !bits.length) bits.push(v.rooms.join(" to "));
  if (v.to !== undefined) {
    bits.push("to " + (typeof v.to === "string" ? v.to : v.to && (v.to.scene || v.to.game) || "?"));
  }
  if (!bits.length && whole) {  // (its first fields, as words)
    for (const [k, x] of Object.entries(v).slice(0, 2)) {
      bits.push(k + " " + (Array.isArray(x) ? x.join(", ") : x && typeof x === "object" ? "..." : String(x)));
    }
  }
  const s = bits.join(" · ");
  return s.length > 72 ? s.slice(0, 70) + "..." : s;
}

// A section opens when a problem's click goes to a field inside it
function useOpen(ptr, initial) {
  const route = useRouteState();
  const [open, setOpen] = useState(initial);
  useEffect(() => {
    if (route.focus && under(route.focus, ptr) && !open) setOpen(true);
  }, [route.seq]);
  return [open, setOpen];
}

function Section({ ptr, label, help, problems, head, actions, children, initial = true, cls = "" }) {
  const [open, setOpen] = useOpen(ptr, initial);
  const here = problems.filter((d) => d.path === ptr);
  return html`<div class=${`f-sec${open ? " open" : ""} ${cls}`} data-ptr=${ptr}>
    <div class="f-sec-head">
      <button type="button" class="f-toggle" aria-expanded=${open} onClick=${() => setOpen(!open)}>
        <${Icon} name="right" size=${12} /><span class="f-sec-label">${label}</span></button>
      ${head}<${Badge} problems=${problems} /><div class="f-actions">${actions}</div>
    </div>
    ${open ? html`<div class="f-sec-body">${help ? html`<div class="f-help">${help}</div>` : null}
      <${ProblemList} list=${here} />${children}</div>` : null}
  </div>`;
}

// Another variant of an anyOf (a message's words or its box; a flag of the project's or the scene's): the value
// becomes that variant's new value, one step of the undo
function VariantPick({ st, value, ptr }) {
  const { list, file } = st.variants;
  return html`<${Select} options=${list.map((_, i) => i)} labels=${list.map((v) => variantLabel(v, file))}
    value=${value === undefined ? undefined : st.chosen} label="which kind"
    onChange=${(i) => store.set(ptr, defaultFor({ s: list[i], file }), "change its kind")} />`;
}

// A thing's kind changed: the fields the new kind has are kept, the ones it needs added
function changeKind(ptr, shapeOf, key, kind) {
  const old = store.get(ptr) || {};
  const next = { ...old, [key]: kind };
  const shape = shapeOf(next);
  const out = {};
  for (const [k, v] of Object.entries(next)) if (shape.props[k] || shape.extra(k)) out[k] = v;
  for (const k of shape.required) if (!(k in out) && shape.props[k]) out[k] = defaultFor(shape.props[k]);
  store.set(ptr, out, "change its kind");
}

export function Field({ sref, ptr, label, required = false, root = false, item = null, onRemove = null,
                        onChange = null, disc = null }) {
  const ctx = useContext(FormContext);
  const value = useProject((p) => get(p, ptr));
  const problems = useProblems(ptr);
  const node = root ? null : ctx.nodeAt(ptr);
  if (node) return html`<${NodeLink} ptr=${ptr} node=${node} problems=${problems} item=${item} onRemove=${onRemove} />`;
  const name = label !== null && label !== undefined ? label : item && (value === null || typeof value !== "object") ?
    String(item.index + 1) : summary(value) || "(new)";
  if (!sref) {
    return html`<${Unknown} ptr=${ptr} label=${name} value=${value} problems=${problems} onRemove=${onRemove} />`;
  }
  const outer = deref(sref.s, sref.file);
  const st = settle(sref, value);
  const s = st.s;
  const help = outer.s.description || s.description;
  const set = onChange || ((v) => store.set(ptr, v, "edit " + words(typeof label === "string" ? label : "a field")));
  const inspect = item && ctx.inspect && value && typeof value === "object" && !Array.isArray(value) ?
    () => ctx.inspect(ptr) : null;
  const actions = html`<${RowActions} item=${item} onRemove=${onRemove} onInspect=${inspect} />`;
  const variant = st.variants ? html`<${VariantPick} st=${st} value=${value} ptr=${ptr} />` : null;
  const row = (control, cls = "") => html`<${Row} ptr=${ptr} label=${name} help=${help} problems=${problems}
    missing=${required && value === undefined} actions=${actions} cls=${cls}>${variant}${control}<//>`;

  if (st.kind && PICKERS[st.kind]) {
    const P = PICKERS[st.kind];
    return row(html`<${P} value=${value} onChange=${set} ptr=${ptr} sref=${outer} label=${name} />`, "pick-" + st.kind);
  }
  if (disc && Array.isArray(disc.options)) {
    return row(html`<${Select} options=${disc.options} value=${value} onChange=${set} label=${name} />`, "disc");
  }
  if (s.const !== undefined) return row(html`<span class="const">${JSON.stringify(s.const)}</span>`);
  if (Array.isArray(s.enum)) {
    return row(html`<${Select} options=${s.enum} value=${value} onChange=${set} label=${name} />`);
  }
  const t = s.type ? (Array.isArray(s.type) ? s.type[0] : s.type) : s.properties || s.allOf ? "object" :
    s.items ? "array" : value !== undefined ? typeOf(value) : null;
  const vt = typeOf(value);
  const wrong = value !== undefined && ((t === "object" && vt !== "object") || (t === "array" && vt !== "array"));
  if (wrong || !t) {
    return row(html`<${RawJson} value=${value} onChange=${set} />${wrong ? html`<div class="f-note warn">This should
      be ${t === "object" ? "a group of fields" : "a list"}: <button type="button" class="linkish"
      onClick=${() => set(defaultFor(sref))}>start it again</button></div>` : null}`);
  }
  if (t === "boolean") return row(html`<${Check} value=${value} onChange=${set} label=${name} />`);
  if (t === "integer" || t === "number") {
    return row(html`<${NumberInput} value=${value} s=${s} onChange=${set} label=${name} />`);
  }
  if (t === "null") return row(html`<span class="const">nothing</span>`);
  if (t === "string") {
    if (s.pattern && s.pattern.startsWith("^SCENE_")) {
      return row(html`<${Combo} value=${value} onChange=${set} list=${lists.scenes} listId="dl-scenes"
        placeholder="SCENE_..." />`);
    }
    const key = String(ptr.slice(ptr.lastIndexOf("/") + 1));
    const long = ["text", "say", "ask", "about", "rgba"].includes(key) ||
      (typeof value === "string" && (value.length > 64 || value.includes("\n")));
    return row(html`<${TextInput} value=${value} onChange=${set} multiline=${long} label=${name}
      pattern=${s.pattern} mono=${key === "rgba"} />`);
  }
  if (t === "array") {
    const v = Array.isArray(value) ? value : [];
    const items = { s: s.items || {}, file: st.file };
    const it = deref(items.s, items.file);
    const scalar = it.s.type === "number" || it.s.type === "integer";
    if (scalar && s.maxItems && s.maxItems <= 4) {
      return row(html`<div class="tuple">${Array.from({ length: s.maxItems }, (_, i) => html`<${NumberInput} small
        key=${i} value=${v[i]} s=${it.s} label=${name + " " + (i + 1)}
        onChange=${(n) => set(Array.from({ length: Math.max(v.length, i + 1) }, (_, k) => (k === i ? n :
          typeof v[k] === "number" ? v[k] : 0)))} />`)}</div>`);
    }
    if ((ptr.endsWith("/cells") || ptr.endsWith("/rows")) && it.s.type === "string") {
      return html`<${Section} ptr=${ptr} label=${name} help=${help} problems=${problems} actions=${actions}
        head=${html`<span class="f-count">${v.length} rows</span>`}><${Cells} ptr=${ptr} value=${v} /><//>`;
    }
    const body = html`<${ListBody} ptr=${ptr} value=${v} items=${items} max=${s.maxItems} />`;
    if (root) return html`<div class="f-root" data-ptr=${ptr}><${ProblemList} list=${problems.filter((d) =>
      d.path === ptr)} />${body}</div>`;
    return html`<${Section} ptr=${ptr} label=${name} help=${help} problems=${problems} actions=${actions}
      head=${html`${variant}<span class="f-count">${v.length}</span>`}>${body}<//>`;
  }
  // An object: its fields, or a group of things by name (a map)
  const v = value && typeof value === "object" && !Array.isArray(value) ? value : {};
  const shape = objectShape(s, st.file, v);
  const body = shape.isMap ? html`<${MapBody} ptr=${ptr} value=${v} shape=${shape} />` :
    html`<${ObjectBody} ptr=${ptr} value=${v} s=${s} file=${st.file} shape=${shape} />`;
  if (root) {
    return html`<div class="f-root" data-ptr=${ptr}>${variant ? html`<div class="f-variant">${variant}</div>` : null}
      <${ProblemList} list=${problems.filter((d) => d.path === ptr)} />${body}</div>`;
  }
  const open = !item || item.count <= 3;
  return html`<${Section} ptr=${ptr} label=${name} help=${item ? null : help} problems=${problems} actions=${actions}
    initial=${open} head=${html`${variant}${item && label !== null ? null : html`<span class="f-sum">${item ?
      "" : summary(value, false)}</span>`}`}>${body}<//>`;
}

function ObjectBody({ ptr, value, s, file, shape }) {
  const req = new Set(shape.required);
  const known = shape.order.filter((k) => k in value || req.has(k));
  const absent = shape.order.filter((k) => !(k in value) && !req.has(k));
  const extras = Object.keys(value).filter((k) => !shape.props[k] && shape.extra(k));
  const unknown = Object.keys(value).filter((k) => !shape.props[k] && !shape.extra(k));
  const needs = shape.constraints.length && !shape.constraints.some((r) => r.every((k) => k in value));
  const shapeOf = (next) => objectShape(s, file, next);
  return html`
    ${needs ? html`<div class="f-note bad">It needs ${shape.constraints.map((r) => r.join(" and ")).join(" or ")}.
      </div>` : null}
    ${known.map((k) => html`<${Field} key=${k} sref=${shape.props[k]} ptr=${join(ptr, k)} label=${k}
      required=${req.has(k)} onRemove=${req.has(k) ? null : () => store.remove(join(ptr, k), "remove " + words(k))}
      disc=${shape.disc && shape.disc.key === k ? shape.disc : null}
      onChange=${shape.disc && shape.disc.key === k ? (kind) => changeKind(ptr, shapeOf, k, kind) : null} />`)}
    ${extras.map((k) => html`<${Field} key=${k} sref=${shape.extra(k)} ptr=${join(ptr, k)} label=${k}
      onRemove=${() => store.remove(join(ptr, k), "remove " + words(k))} />`)}
    ${unknown.map((k) => html`<${Field} key=${k} sref=${null} ptr=${join(ptr, k)} label=${k}
      onRemove=${() => store.remove(join(ptr, k), "remove " + words(k))} />`)}
    ${absent.length ? html`<div class="f-more"><span class="f-more-label">Add</span>${absent.map((k) => html`<button
      type="button" class="chip" key=${k} data-add=${k} title=${deref(shape.props[k].s, shape.props[k].file).s
        .description || ""} onClick=${() => store.set(join(ptr, k), defaultFor(shape.props[k]), "add " + words(k))}>
      ${words(k)}</button>`)}</div>` : null}`;
}

// The screen's own new entry for a list or a group (a scene with its room, a room joined by a door), if it has one
function useAdder(ptr) {
  const ctx = useContext(FormContext);
  const fn = ctx.adder && ctx.adder(ptr);
  return fn ? () => {
    const made = fn();
    if (made && ctx.nodeAt(made)) ctx.go(made);
  } : null;
}

function ListBody({ ptr, value, items, max }) {
  const special = useAdder(ptr);
  const it = deref(items.s, items.file);
  const kinds = objectShape(it.s, it.file, {}).disc;
  const add = (v) => store.insert(join(ptr, "-"), v, "add to " + words(ptr.slice(ptr.lastIndexOf("/") + 1)));
  const full = max !== undefined && value.length >= max;
  return html`${value.map((_, i) => html`<${Field} key=${i} sref=${items} ptr=${join(ptr, i)} label=${null}
      item=${{ index: i, count: value.length, up: () => store.move(join(ptr, i), join(ptr, i - 1), "move up"),
               down: () => store.move(join(ptr, i), join(ptr, i + 1), "move down") }}
      onRemove=${() => store.remove(join(ptr, i), "remove " + summary(value[i]))} />`)}
    ${full ? null : special ? html`<div class="f-add"><${Button} small icon="plus" onClick=${special}>Add<//></div>` :
      kinds ? html`<div class="f-add"><${Select} options=${kinds.options} value=${undefined}
        blank="Add a..." label="add a new one of this kind" onChange=${(k) => {
          const shape = objectShape(it.s, it.file, { [kinds.key]: k });
          const v = { [kinds.key]: k };
          for (const r of shape.required) if (!(r in v) && shape.props[r]) v[r] = defaultFor(shape.props[r]);
          add(v);
        }} /></div>` :
      html`<div class="f-add"><${Button} small icon="plus" onClick=${() => add(defaultFor(items))}>Add<//></div>`}`;
}

// A name of a group by name (a message's, a talk's, a card's), renamed where it is; onRenamed(new pointer)
export function KeyEdit({ ptr, k, pattern, onRenamed }) {
  const [draft, setDraft] = useState(null);
  const done = () => {
    const n = draft;
    setDraft(null);
    if (n === null || n === k || !n) return;
    if (pattern && !new RegExp(pattern, "u").test(n)) return;
    if (store.get(join(ptr, n)) !== undefined) return;
    // (a message's, a talk's or a card's uses renamed with it, the same step: refs.js)
    if (!renameKey(ptr, k, n, "rename " + k)) return;
    if (onRenamed) onRenamed(join(ptr, n));
  };
  return html`<input class="in key mono" value=${draft === null ? k : draft} aria-label="its name"
    onInput=${(e) => setDraft(e.currentTarget.value)} onBlur=${done}
    onKeyDown=${(e) => e.key === "Enter" && e.currentTarget.blur()} onClick=${(e) => e.stopPropagation()} />`;
}

function MapBody({ ptr, value, shape }) {
  const keys = Object.keys(value);
  const special = useAdder(ptr);
  const add = special || (() => {
    let k = "new";
    for (let i = 2; k in value; i++) k = "new" + i;
    if (shape.extra(k) === null) for (const c of "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ") {
      if (!(c in value) && shape.extra(c)) {
        k = c;
        break;
      }
    }
    store.insert(join(ptr, k), defaultFor(shape.extra(k) || { s: {}, file: "" }), "add " + k);
  });
  return html`${keys.map((k) => html`<${Field} key=${k} sref=${shape.extra(k)} ptr=${join(ptr, k)}
      label=${html`<${KeyEdit} ptr=${ptr} k=${k} />`}
      onRemove=${() => store.remove(join(ptr, k), "remove " + k)} />`)}
    <div class="f-add"><${Button} small icon="plus" onClick=${add}>Add<//></div>`;
}

// A room's plan: its rows of letters, one a line
function Cells({ ptr, value }) {
  return html`<textarea class="in mono cells" spellcheck="false" aria-label="cells, row by row"
    rows=${Math.min(24, value.length + 1)} value=${value.join("\n")}
    onInput=${(e) => store.set(ptr, e.currentTarget.value.split("\n"), "edit cells")} />`;
}

// A value the format leaves open: its JSON, written back once it reads
function RawJson({ value, onChange }) {
  const [draft, setDraft] = useState(null);
  const text = value === undefined ? "" : JSON.stringify(value);
  let bad = false;
  if (draft !== null) {
    try {
      JSON.parse(draft);
    } catch (e) {
      bad = true;
    }
  }
  return html`<textarea class=${"in mono" + (bad ? " bad" : "")} rows=${Math.min(6, 1 + text.length / 60 | 0)}
    value=${draft !== null ? draft : text} onBlur=${() => setDraft(null)} onInput=${(e) => {
      setDraft(e.currentTarget.value);
      try {
        onChange(JSON.parse(e.currentTarget.value));
      } catch (err) { /* kept as a draft until it reads */ }
    }} />`;
}

// A key the format doesn't know: shown as it is, read-only, and kept
function Unknown({ ptr, label, value, problems, onRemove }) {
  return html`<${Row} ptr=${ptr} label=${label} problems=${problems} cls="unknown"
    actions=${html`<${RowActions} onRemove=${onRemove} removeTitle="Remove it from the project" />`}>
    <pre class="raw">${JSON.stringify(value, null, 1)}</pre>
    <div class="f-note warn">The format doesn't know this: it's kept as it is.</div><//>`;
}

// A thing with a place of its own in the tree (a scene in the scenes, a room in a scene): a link to it
function NodeLink({ ptr, node, problems, item, onRemove }) {
  const ctx = useContext(FormContext);
  return html`<div class="f-link" data-ptr=${ptr}>
    <button type="button" class="f-link-go" onClick=${() => ctx.go(ptr)}><${Icon} name="right" size=${12} />
      <span class="f-link-label">${node.label}</span>${node.note ? html`<span class="f-link-note">${node.note}
      </span>` : null}</button><${Badge} problems=${problems} />
    <div class="f-actions"><${RowActions} item=${item} onRemove=${node.section ? null : onRemove} /></div></div>`;
}

export { parent };
