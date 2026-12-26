// The project's format, maker/schema/*.json (served as schema/), read as the forms need it: $ref across files, anyOf
// (the variant a value fits), allOf of if/then on a key (put.schema.json's "kind", a piece's "piece"), and the kinds
// of common.schema.json, each a picker (forms/pickers.js).
//
// A schema here is a pair {s, file}: a node of a file and the file its relative $refs are in.
import { get as ptrGet, parse, same } from "../lib/pointer.js";

export const ROOT = "project.schema.json";
const files = new Map();

function refsIn(node, out) {
  if (Array.isArray(node)) node.forEach((n) => refsIn(n, out));
  else if (node && typeof node === "object") {
    if (typeof node.$ref === "string") out.push(node.$ref);
    Object.values(node).forEach((n) => refsIn(n, out));
  }
  return out;
}

// Every file the project's schema reaches, from project.schema.json by its $refs (never a list of them)
export async function loadSchemas(base = new URL("schema/", document.baseURI).href) {
  const todo = [ROOT];
  while (todo.length) {
    const name = todo.pop();
    if (files.has(name)) continue;
    const r = await fetch(base + name);
    if (!r.ok) throw new Error(`the format's ${name}: ${r.status}`);
    const doc = await r.json();
    files.set(name, doc);
    for (const ref of refsIn(doc, [])) {
      const f = ref.split("#")[0];
      if (f && !files.has(f)) todo.push(f);
    }
  }
  return [...files.keys()];
}

export const schemaFiles = () => files;

// A $ref's other def that a picker takes, besides every def of common.schema.json's
const KINDS = { "room.schema.json#/$defs/cell": "cell" };

// The node a schema is, its $refs followed (a $ref's sibling keys, its description, win over its target's), and its
// kind: the first common.schema.json def on the way (pos, yaw, color, message, flag, entrance, actor...)
export function deref(s, file) {
  let kind = null, extra = null;
  for (let n = 0; s && typeof s === "object" && typeof s.$ref === "string"; n++) {
    if (n > 40) throw new Error("a loop of $refs at " + s.$ref);
    const [f, frag = ""] = s.$ref.split("#");
    const target = f || file;
    const { $ref, ...rest } = s;
    extra = extra ? { ...rest, ...extra } : rest;
    if (!kind) {
      kind = target === "common.schema.json" && frag.startsWith("/$defs/") ? frag.slice(7) :
        KINDS[target + "#" + frag] || null;
    }
    const doc = files.get(target);
    if (!doc) throw new Error("no schema " + target);
    s = frag ? ptrGet(doc, frag) : doc;
    file = target;
  }
  return { s: extra && Object.keys(extra).length ? { ...s, ...extra } : s || {}, file, kind };
}

export function typeOf(v) {
  if (v === null) return "null";
  if (Array.isArray(v)) return "array";
  if (typeof v === "number") return Number.isInteger(v) ? "integer" : "number";
  return typeof v;
}

const typeOk = (t, v) => t === typeOf(v) || (t === "number" && typeOf(v) === "integer");
const isShape = (v) => v && (v.$ref || v.type || v.enum || v.const !== undefined || v.properties || v.anyOf);

// The alternatives a value can take: anyOf's, or a list of types. An anyOf of "required" lists only (a thing's pos or
// cell) is a rule, not alternatives: constraintsOf
export function variantsOf(s) {
  if (Array.isArray(s.anyOf) && s.anyOf.some(isShape)) return s.anyOf;
  if (Array.isArray(s.type)) return s.type.map((t) => ({ type: t, description: t }));
  return null;
}

export const constraintsOf = (s) => (Array.isArray(s.anyOf) && !s.anyOf.some(isShape) ?
  s.anyOf.map((a) => a.required || []).filter((r) => r.length) : []);

let reCache = new Map();
const re = (p) => {
  if (!reCache.has(p)) reCache.set(p, new RegExp(p, "u"));
  return reCache.get(p);
};

// An object's fields: its properties, and those of the if/then its discriminator's value picks (allOf), with every
// required key; closed when unknown keys aren't allowed; extra(key) the schema of a key past its properties (a map's)
export function objectShape(s, file, value) {
  const props = {}, order = [];
  const required = new Set(s.required || []);
  let closed = s.additionalProperties === false;
  let more = s.additionalProperties && typeof s.additionalProperties === "object" ? { s: s.additionalProperties, file } :
    null;
  const add = (src, f) => {
    for (const [k, ps] of Object.entries(src.properties || {})) {
      if (!props[k]) {
        order.push(k);
        props[k] = { s: ps, file: f };
      }
    }
  };
  add(s, file);
  let disc = null;
  for (const a of s.allOf || []) {
    const cond = a.if && a.if.properties;
    if (!cond) continue;
    const key = Object.keys(cond)[0];
    const c = cond[key] && cond[key].const;
    if (c === undefined) continue;
    if (!disc) disc = { key, options: [] };
    disc.options.push(c);
    if (value && typeof value === "object" && value[key] === c && a.then) {
      const t = deref(a.then, file);
      add(t.s, t.file);
      (t.s.required || []).forEach((r) => required.add(r));
      if (t.s.additionalProperties === false) closed = true;
      else if (t.s.additionalProperties && typeof t.s.additionalProperties === "object") {
        more = { s: t.s.additionalProperties, file: t.file };
      }
      disc.chosen = c;
    }
  }
  if (disc && props[disc.key]) {
    const d = deref(props[disc.key].s, props[disc.key].file).s;
    if (Array.isArray(d.enum)) disc.options = d.enum.slice();
  }
  const patterns = Object.entries(s.patternProperties || {});
  const extra = (k) => {
    for (const [p, ps] of patterns) if (re(p).test(k)) return { s: ps, file };
    return more;
  };
  const isMap = !order.length && (!!more || patterns.length > 0);
  return { props, order, required: [...required], closed, extra, disc, isMap, constraints: constraintsOf(s) };
}

// Whether a value keeps to a schema (deep, as far as the forms need: types, enums, consts, patterns, ranges, lengths,
// required and closed objects)
export function fits(s0, file0, v, depth = 0) {
  const { s, file } = deref(s0, file0);
  if (depth > 8) return true;
  if (s.const !== undefined && !same(s.const, v)) return false;
  if (Array.isArray(s.enum) && !s.enum.some((e) => same(e, v))) return false;
  if (Array.isArray(s.anyOf) && s.anyOf.some(isShape) && !s.anyOf.some((x) => fits(x, file, v, depth + 1))) {
    return false;
  }
  if (s.type) {
    const ts = Array.isArray(s.type) ? s.type : [s.type];
    if (!ts.some((t) => typeOk(t, v))) return false;
  }
  const t = typeOf(v);
  if (t === "string") {
    if (s.pattern && !re(s.pattern).test(v)) return false;
    if (s.minLength && v.length < s.minLength) return false;
  } else if (t === "number" || t === "integer") {
    if (s.minimum !== undefined && v < s.minimum) return false;
    if (s.maximum !== undefined && v > s.maximum) return false;
  } else if (t === "array") {
    if (s.minItems && v.length < s.minItems) return false;
    if (s.maxItems !== undefined && v.length > s.maxItems) return false;
    if (s.items && !v.every((x) => fits(s.items, file, x, depth + 1))) return false;
  } else if (t === "object" && (s.properties || s.required || s.additionalProperties !== undefined || s.allOf ||
                                s.patternProperties)) {
    const o = objectShape(s, file, v);
    if (o.required.some((k) => !(k in v))) return false;
    for (const [k, x] of Object.entries(v)) {
      const p = o.props[k] || o.extra(k);
      if (!p) {
        if (o.closed) return false;
        continue;
      }
      if (!fits(p.s, p.file, x, depth + 1)) return false;
    }
  }
  return true;
}

// The variant a value is: the first it fits, or the nearest (its type, then how many of its keys it knows)
export function chooseVariant(variants, file, value) {
  if (value === undefined) return 0;
  let best = 0, top = -1;
  variants.forEach((v, i) => {
    let score = 0;
    if (fits(v, file, value)) score = 1000;
    const { s, file: f } = deref(v, file);
    const ts = s.type ? (Array.isArray(s.type) ? s.type : [s.type]) : s.enum ? s.enum.map(typeOf) :
      s.const !== undefined ? [typeOf(s.const)] : [];
    if (ts.some((t) => typeOk(t, value))) score += 100;
    if (typeOf(value) === "object" && (s.properties || s.allOf)) {
      const o = objectShape(s, f, value);
      for (const k of Object.keys(value)) score += o.props[k] ? 2 : -1;
      score -= o.required.filter((k) => !(k in value)).length * 3;
    }
    if (score > top) {
      top = score;
      best = i;
    }
  });
  return best;
}

// A schema settled for a value: $refs followed and its variant chosen, again until it's one shape. A kind (a
// picker's) stops there, unless `through` (a walk to a pointer under it)
export function settle(sref, value, through = false) {
  let { s, file, kind } = deref(sref.s, sref.file);
  let variants = null, chosen = -1;
  for (let n = 0; n < 6 && (!kind || through); n++) {
    const vs = variantsOf(s);
    if (!vs) break;
    const i = chooseVariant(vs, file, value);
    if (!variants) {
      variants = { list: vs, file, outer: s };
      chosen = i;
    }
    const d = deref(vs[i], file);
    s = { ...d.s, description: d.s.description || s.description };
    file = d.file;
    kind = kind || d.kind;
  }
  return { s, file, kind, variants, chosen };
}

// The schema of a pointer in the project, walked from the top with the project's own values (a variant picked by its
// value, a thing's kind by its "kind"), or null where the format has none
export function schemaAt(ptr, project) {
  let cur = { s: { $ref: ROOT }, file: ROOT };
  let v = project;
  for (const k of parse(ptr)) {
    const { s, file } = settle(cur, v, true);
    const t = typeOf(v);
    if (t === "array") cur = s.items ? { s: s.items, file } : null;
    else if (t === "object") {
      const o = objectShape(s, file, v);
      cur = o.props[k] || o.extra(k);
    } else cur = null;
    if (!cur) return null;
    v = v == null ? undefined : Array.isArray(v) ? v[+k] : v[k];
  }
  return cur;
}

const clone = (v) => (v === undefined ? undefined : JSON.parse(JSON.stringify(v)));

// A value of the kinds that has a better start than its type's
const KIND_DEFAULTS = { pos: [0, 0, 0], cell: [0, 0], color: [200, 200, 200], yaw: 0, time: "6:00", gi: "GI_RUPEE_GREEN",
                        song: null, entrance: "back" };

// A new value for a schema: its default, const or first enum value; an object with its required keys; a list with its
// fewest items; a number in its range
export function defaultFor(sref, depth = 0) {
  const { s, file, kind } = deref(sref.s, sref.file);
  if (s.default !== undefined) return clone(s.default);
  if (s.const !== undefined) return clone(s.const);
  if (Array.isArray(s.enum)) return clone(s.enum[0]);
  if (kind && KIND_DEFAULTS[kind] !== undefined) return clone(KIND_DEFAULTS[kind]);
  const vs = variantsOf(s);
  if (vs) return defaultFor({ s: vs[0], file }, depth + 1);
  const t = Array.isArray(s.type) ? s.type[0] : s.type;
  if (t === "object" || (!t && (s.properties || s.allOf))) {
    const o = {};
    if (depth > 5) return o;
    const shape = objectShape(s, file, {});
    if (shape.disc) o[shape.disc.key] = shape.disc.options[0];
    const full = objectShape(s, file, o);
    for (const k of full.required) {
      if (!(k in o) && full.props[k]) o[k] = defaultFor(full.props[k], depth + 1);
    }
    return o;
  }
  if (t === "array") return Array.from({ length: s.minItems || 0 }, () => defaultFor({ s: s.items || {}, file },
                                                                                      depth + 1));
  if (t === "string") return "";
  if (t === "integer" || t === "number") {
    if (s.minimum !== undefined && s.minimum > 0) return s.minimum;
    if (s.maximum !== undefined && s.maximum < 0) return s.maximum;
    return 0;
  }
  if (t === "boolean") return false;
  return null;
}

// A variant's name for its menu: its description, or its type or value
export function variantLabel(v, file) {
  const { s, kind } = deref(v, file);
  if (s.description) return s.description;
  if (s.const !== undefined) return JSON.stringify(s.const);
  if (Array.isArray(s.enum)) return s.enum.map((e) => JSON.stringify(e)).join(" or ");
  if (kind) return kind;
  return { string: "A name", integer: "A whole number", number: "A number", boolean: "Yes or no", null: "Nothing",
           array: "A list", object: "A group of fields" }[Array.isArray(s.type) ? s.type[0] : s.type] || "Something";
}
