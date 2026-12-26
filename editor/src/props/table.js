// The game's own things a maker can put (a "prop"), as the format has them: makerkit/parts/props.py's table, which its
// schema carries (schema/props.schema.json's "props"), so what each has is said once. Plain functions of the project's
// values; what they're called is words.js's, what they look like looks.js's.
//
//   propRows()          {name: its row}: variant, size, speed, colour (its choices, the first what it is unless it says),
//                       path ("free" | "needed"), straight, round, breaks, wait, cells, chain [least, most, usual], drop,
//                       flag, flags {sets | appears_on | gone_on | moves_on | stops_on: "free" | "needed" | "cells" |
//                       [need, variant]}, keep ("dungeon" | "field", or by variant), water, hangs, wall, up
//   rowOf(v)            a thing's row (null: it's none of them)
//   choiceOf(v, key)    what one of its choices is: said, or its first
//   needOf(v, key)      whether it can't do without a flag: true, false (it may have one), or null (it has none such)
//   fitsHere(name, scene, variant)   whether a scene has what it's made of (the dungeon's keep, or the field's)
//   setsFlag(v)         whether it can set something off (as it's broken, melted, pressed...)
//   waitsKey(v)         which flag it can wait on ("appears_on", "gone_on", "moves_on" or "stops_on"), or null
//   overPits(v)         whether it may be put over a pit; topOver(v), how high its top is over its own place there
import { schemaFiles } from "../forms/schema.js";

export function propRows() {
  const doc = schemaFiles().get("props.schema.json");
  return (doc && doc.props) || {};
}
export const isProp = (v) => !!v && v.kind === "prop";
export function rowOf(v) {
  const rows = propRows();
  return isProp(v) && Object.hasOwn(rows, v.prop) ? rows[v.prop] : null;
}

const CHOICES = ["variant", "size", "speed", "colour"];
export function choiceOf(v, key) {
  const row = propRows()[v && v.prop];
  if (!row) return v ? v[key] : undefined;
  if (key === "chain") return Number.isInteger(v.chain) ? v.chain : (row.chain || [0, 0, 0])[2];
  if (!CHOICES.includes(key)) return v[key];
  return row[key] ? (row[key].includes(v[key]) ? v[key] : row[key][0]) : undefined;
}

export function needOf(v, key) {
  const row = rowOf(v);
  let need = row && row.flags && row.flags[key];
  if (!need) return null;
  if (Array.isArray(need)) {
    if (choiceOf(v, "variant") !== need[1]) return null;
    need = need[0];
  }
  if (need === "cells") return (v.cells ?? 1) > 0 || null;  // (a statue that isn't pushed sets nothing off)
  return need === "needed";
}

// (an outdoor scene has the field's keep, one whose kind is "dungeon" its own: a scene has the one or the other)
export function fitsHere(name, scene, variant = null) {
  const keep = (propRows()[name] || {}).keep;
  const of = keep && typeof keep === "object" ? keep[variant] : keep;
  if (!of || !scene) return true;
  const dungeon = (scene.kind || "dungeon") === "dungeon";
  return of === "dungeon" ? dungeon : !dungeon && !!scene.outdoor;
}

export const setsFlag = (v) => needOf(v, "sets") !== null;
const WAITS = ["appears_on", "gone_on", "moves_on", "stops_on"];
export function waitsKey(v) {
  const flags = (rowOf(v) || {}).flags || {};
  return WAITS.find((k) => k in flags) || null;
}

// (what Link stands on, each with how high its top is over its actor's own place)
const OVER = { deku_lift: 0, wooden_lift: 0, flower_lift: 0, bean_lift: 0, falling_lift: 10, pirate_lift: 0, tower_block: 80,
               lens_platform: 20, spinning_flowers: 0, water_jet: 240 };
const flatWeb = (v) => v.prop === "web" && v.variant === "floor";
export const overPits = (v) => isProp(v) && (Object.hasOwn(OVER, v.prop) || flatWeb(v));
export const topOver = (v) => (isProp(v) && OVER[v.prop]) || 0;
