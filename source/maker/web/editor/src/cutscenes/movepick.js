// The cutscene maker's picker of ready animations (README.md, "Ready animations"): moves.js's, by group and by a
// search, each a little figure in its most telling moment that plays when it's pointed at (or has the focus). A click
// hands the move to whoever asked: a new clip, a pose clip made into it, or a doll acting it out in the puppet studio.
import { html, useEffect, useMemo, useRef, useState } from "../lib/html.js";
import { bendOf, flipped, poseAt, travelAt } from "./rig.js";
import { drawPicture } from "./puppet.js";
import { MOVES, MOVE_GROUPS, findMoves, keysOf, moveOf, secondsOf } from "./moves.js";

const WAY = 35;            // where the little figure's looked at from (degrees round from its front)
const WIDE = 52, HIGH = 104, UNDER = 14;  // what of it is seen, in the game's units: either side, up, and below the floor
const FOLLOW = 26;         // how far off the floor it is before it's followed up

// The figure as it is `t` seconds into a move, followed as it goes
function show(canvas, keys, t, colours) {
  const { move, spin, flip } = travelAt(keys, t);
  const doll = { pos: [0, 0, 0], yaw: spin, lift: move[1], bends: flipped(poseAt(keys, t), flip) };
  const up = Math.max(0, move[1] - FOLLOW);
  drawPicture(canvas, { link: doll }, [-WIDE, up - UNDER, WIDE, up + HIGH - UNDER], WAY, { link: "link" }, colours);
}

// A move's most telling moment: its key bent and moved the most
const moments = new Map();
function momentOf(m) {
  if (!moments.has(m.id)) {
    let best = [0, -1];
    for (const k of keysOf(m)) {
      let much = Math.min(200, Math.abs((k.move || [0, 0])[1]) * 2);
      for (const j of Object.keys(k.bends)) much += bendOf(k.bends, j).reduce((s, n) => s + Math.min(120, Math.abs(n)), 0);
      if (much > best[1]) best = [k.at, much];
    }
    moments.set(m.id, best[0]);
  }
  return moments.get(m.id);
}

function MoveTile({ m, on, off, onPick }) {
  const canvas = useRef(null);
  const raf = useRef(0);
  const colours = () => {
    const css = getComputedStyle(canvas.current);
    const c = (v) => css.getPropertyValue(v).trim();
    return { link: c("--pp-link"), other: c("--pp-other"), line: c("--pp-line"), floor: c("--pp-floor") };
  };
  const still = () => {
    cancelAnimationFrame(raf.current);
    raf.current = 0;
    if (canvas.current) show(canvas.current, keysOf(m), momentOf(m), colours());
  };
  useEffect(() => {
    still();
    return () => cancelAnimationFrame(raf.current);
  }, [m]);
  const play = () => {
    if (raf.current) return;
    const keys = keysOf(m, m.loop === undefined ? 1 : 3);
    const end = keys[keys.length - 1].at + 0.35, t0 = performance.now(), look = colours();
    const tick = (now) => {
      show(canvas.current, keys, ((now - t0) / 1000) % end, look);
      raf.current = requestAnimationFrame(tick);
    };
    raf.current = requestAnimationFrame(tick);
  };
  return html`<button type="button" class=${"mv-tile" + (on ? " on" : "")} data-move=${m.id} disabled=${off}
    aria-pressed=${on} title=${`${m.words}: ${secondsOf(m)}s${m.loop === undefined ? "" : ", goes round"}`}
    onPointerEnter=${play} onPointerLeave=${still} onFocus=${play} onBlur=${still} onClick=${() => onPick(m)}>
    <canvas ref=${canvas} width="156" height="156" aria-hidden="true" />
    <span>${m.words}</span>
    <small>${secondsOf(m)}s${m.loop === undefined ? "" : " \u21bb"}${m.fx ? " \u2726" : ""}</small></button>`;
}

let last = MOVE_GROUPS[0][0];  // the group looked at last (it's open the next time too)

/**
 * The picker: `onPick(move)`, `value` the id of the one chosen, `fx` whether an epic one brings its flashes, shakes and
 * sounds and `setFx` to change that (left out: not asked)
 */
export function MovePicker({ onPick, value, fx, setFx, room = Infinity }) {
  const chosen = moveOf(value);
  const [group, setGroup] = useState(chosen ? chosen.group : last);
  const [query, setQuery] = useState("");
  const found = useMemo(() => (query.trim() ? findMoves(query) : MOVES.filter((m) => m.group === group)), [group, query]);
  const about = MOVE_GROUPS.find((g) => g[0] === group);
  return html`<div class="mv" data-moves=${found.length}>
    <input type="search" class="ct-anim-search" placeholder=${`Find one of ${MOVES.length}: laugh, kick, fly...`}
      value=${query} aria-label="Find a ready animation" data-move-search onInput=${(e) => setQuery(e.currentTarget.value)} />
    <div class="ct-anim-groups">${MOVE_GROUPS.map(([id, w, tip]) => html`<button type="button" key=${id} title=${tip}
      class=${"ct-chip" + (id === group && !query.trim() ? " on" : "")} aria-pressed=${id === group && !query.trim()}
      data-move-group=${id} onClick=${() => {
        last = id;
        setGroup(id);
        setQuery("");
      }}>${w} <small>${MOVES.filter((m) => m.group === id).length}</small></button>`)}</div>
    <p class="ct-hint">${query.trim() ? `${found.length} found. ` : `${about[2]}. `}Point at one to see it move.</p>
    <div class="mv-tiles">
      ${found.map((m) => html`<${MoveTile} key=${m.id} m=${m} on=${m.id === value} off=${keysOf(m).length > room}
        onPick=${onPick} />`)}
      ${found.length ? null : html`<p class="ct-hint">None of them is called that.</p>`}
    </div>
    ${setFx ? html`<label class="mv-fx"><input type="checkbox" checked=${fx} data-move-fx
      onChange=${(e) => setFx(e.currentTarget.checked)} /> Epic ones (\u2726) bring their flashes, shakes and
      sounds</label>` : null}
  </div>`;
}
