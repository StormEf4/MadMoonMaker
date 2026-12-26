// A person's hours over the three days, as a timeline: a row a day, each from 6:00 to 6:00 the next morning (the
// game's day turns at dawn: the night after a day is that day's), the night shaded. Each stretch of its "hours" is a
// bar on its days' rows: dragged to move it, its ends dragged to change when it starts and stops, dragged to another
// row to change its day (a stretch of one day), and chosen to say where they are then. A drag is one step of the undo.
//
// A stretch (people.schema.json): {"from": "6:00", "to": "18:00", "days": [1, 2, 3], "at": [x, y, z] | "walk":
// [[x, y, z], ...], "when": FLAG}: from up to to (across midnight when to is earlier; the same: all day). The first
// stretch that holds is where they are; with none, they're away.
import { html, useRef, useState } from "../lib/html.js";

export const DAY = 1440;
const STEP = 15;
const MIN_LEN = 15;

export function toMin(s) {
  const m = /^(\d{1,2}):(\d{2})$/.exec(typeof s === "string" ? s.trim() : "");
  if (!m || +m[2] > 59 || +m[1] > 24) return null;
  return (+m[1] * 60 + +m[2]) % DAY;
}
export const toTime = (min) => {
  const m = ((Math.round(min) % DAY) + DAY) % DAY;
  return `${Math.floor(m / 60)}:${String(m % 60).padStart(2, "0")}`;
};
// Minutes from 6:00 (the timeline's left), and back
const axis = (min) => (min - 360 + DAY) % DAY;
const fromAxis = (a) => (a + 360) % DAY;
const snap = (v) => Math.round(v / STEP) * STEP;

export const daysOf = (h) => (Array.isArray(h && h.days) && h.days.length ? h.days : [1, 2, 3]);

// A stretch's pieces on its row: [{a, b, left, right}] in minutes from 6:00; left/right: which end of it is the
// stretch's "from" or "to" (null where the piece meets the row's end)
export function pieces(h) {
  const f = toMin(h && h.from !== undefined ? h.from : "0:00");
  const t = toMin(h && h.to !== undefined ? h.to : "0:00");
  if (f === null || t === null) return [];
  if (f === t) return [{ a: 0, b: DAY, left: "all", right: "all" }];
  const a = axis(f);
  let b = axis(t);
  if (b === 0) b = DAY;
  if (a < b) return [{ a, b, left: "from", right: "to" }];
  return [{ a, b: DAY, left: "from", right: null }, { a: 0, b, left: null, right: "to" }];
}

// How long it holds, in minutes
export const length = (h) => {
  const f = toMin(h.from || "0:00"), t = toMin(h.to || "0:00");
  return f === t ? DAY : (t - f + DAY) % DAY;
};

export function whereWords(h) {
  if (Array.isArray(h.walk)) return `walks ${h.walk.length} points`;
  if (Array.isArray(h.at)) return "stands at a spot";
  return "stands where they're put";
}

export function stretchWords(h) {
  const d = daysOf(h);
  const days = d.length === 3 ? "every day" : d.length === 1 ? `day ${d[0]}` : `days ${d.join(" and ")}`;
  const when = length(h) === DAY ? "all day" : `${h.from || "0:00"} to ${h.to || "0:00"}`;
  return `${days}, ${when}: ${whereWords(h)}`;
}

const TICKS = [[0, "6:00"], [360, "12:00"], [720, "18:00"], [1080, "0:00"], [1440, "6:00"]];

// The timeline. hours: the person's list; onChange(list, label) writes it (one step); selected/onSelect: the stretch
// chosen; onAdd(day, minute): a new stretch where a row's empty part was double-clicked
export function HoursTimeline({ hours, onChange, selected, onSelect, onAdd }) {
  const list = Array.isArray(hours) ? hours : [];
  const rows = useRef(null);
  const [drag, setDrag] = useState(null);  // {i, part, start, row, orig, now}
  const shown = drag && drag.now ? drag.now : list;
  const at = (e) => {
    // (the minute from 6:00 and the day row under the pointer)
    const box = rows.current.querySelector(".pp-track").getBoundingClientRect();
    const a = ((e.clientX - box.left) / box.width) * DAY;
    const rowEls = [...rows.current.querySelectorAll(".pp-day")];
    let row = null;
    rowEls.forEach((el, k) => {
      const r = el.getBoundingClientRect();
      if (e.clientY >= r.top && e.clientY < r.bottom) row = k + 1;
    });
    return [a, row];
  };
  const begin = (e, i, part, piece) => {
    if (e.button !== 0) return;
    e.stopPropagation();
    e.preventDefault();
    e.currentTarget.setPointerCapture(e.pointerId);
    onSelect(i);
    const [a, row] = at(e);
    setDrag({ i, part, piece, start: a, row, orig: list, now: null, el: e.currentTarget });
  };
  const move = (e) => {
    if (!drag) return;
    const [a, row] = at(e);
    const h = drag.orig[drag.i];
    const f = toMin(h.from || "0:00"), t = toMin(h.to || "0:00");
    const next = { ...h };
    if (drag.part === "body") {
      if (f !== t) {
        const delta = snap(a - drag.start);
        next.from = toTime(f + delta);
        next.to = toTime(t + delta);
      }
      if (row && daysOf(h).length === 1 && row !== daysOf(h)[0]) next.days = [row];
    } else if (drag.part === "left") {
      // its start, within its piece: never past its end, never across 6:00
      // (a piece that runs to the row's end is the later half of a stretch across 6:00: its other half ends at "to")
      const p = drag.piece;
      const hi = (p.right === null ? DAY : p.b) - MIN_LEN;
      const lo = p.right === null ? axis(t) + MIN_LEN : 0;
      const na = Math.max(lo, Math.min(hi, snap(p.a + a - drag.start)));  // (by the pointer's move: no jump)
      next.from = toTime(fromAxis(na));
      if (p.left === "all") next.to = "6:00";
    } else if (drag.part === "right") {
      const p = drag.piece;
      const lo = (p.left === null ? 0 : p.a) + MIN_LEN;
      const hi = p.left === null ? axis(f) - MIN_LEN : DAY;
      const nb = Math.max(lo, Math.min(hi, snap(p.b + a - drag.start)));
      next.to = toTime(fromAxis(nb % DAY));
      if (p.right === "all") next.from = "6:00";
    }
    const now = drag.orig.slice();
    now[drag.i] = next;
    setDrag({ ...drag, now });
  };
  const end = (e) => {
    if (!drag) return;
    const d = drag;
    setDrag(null);
    if (d.el && d.el.hasPointerCapture && d.el.hasPointerCapture(e.pointerId)) d.el.releasePointerCapture(e.pointerId);
    if (!d.now) return;
    const before = d.orig[d.i], after = d.now[d.i];
    if (before.from === after.from && before.to === after.to && JSON.stringify(before.days) ===
        JSON.stringify(after.days)) return;
    onChange(d.now, d.part === "body" ? "move a stretch of the hours" : "change when a stretch of the hours ends");
  };
  const dbl = (e, day) => {
    if (!onAdd || e.target.closest(".pp-bar")) return;
    const box = e.currentTarget.getBoundingClientRect();
    const a = Math.floor((((e.clientX - box.left) / box.width) * DAY) / 60) * 60;
    onAdd(day, fromAxis(a));
  };
  // (drawn last first: the first stretch that holds is where they are, so it's on top)
  const order = shown.map((h, i) => i).reverse();
  return html`<div class="pp-hours" ref=${rows} onPointerMove=${move} onPointerUp=${end}
      onPointerCancel=${() => setDrag(null)}>
    <div class="pp-ticks"><span class="pp-daylabel" />
      <div class="pp-tickrow">${TICKS.map(([a, t]) => html`<span key=${a} style=${`left:${(a / DAY) * 100}%`}>${t}</span>`)}
      </div></div>
    ${[1, 2, 3].map((day) => html`<div class="pp-day" key=${day} data-day=${day}>
      <span class="pp-daylabel">Day ${day}</span>
      <div class="pp-track" onDblClick=${(e) => dbl(e, day)} title="Double-click an empty part to add a stretch">
        <span class="pp-night" />
        ${TICKS.slice(1, 4).map(([a]) => html`<span class="pp-tick" key=${a} style=${`left:${(a / DAY) * 100}%`} />`)}
        ${order.filter((i) => shown[i] && daysOf(shown[i]).includes(day)).map((i) => pieces(shown[i]).map((p, n) =>
          html`<div key=${i + "-" + n} class=${"pp-bar" + (i === selected ? " on" : "") + (drag && drag.i === i ?
              " dragging" : "")} data-stretch=${i} style=${`left:${(p.a / DAY) * 100}%;width:${((p.b - p.a) / DAY) *
              100}%`} title=${stretchWords(shown[i])}
            onPointerDown=${(e) => begin(e, i, "body", p)}>
            ${p.left !== null ? html`<span class="pp-grip l" data-end="from"
              onPointerDown=${(e) => begin(e, i, "left", p)} />` : null}
            <span class="pp-bar-label">${i + 1}${p.b - p.a >= 150 ? html` <small>${i === selected || (drag &&
              drag.i === i) ? (length(shown[i]) === DAY ? "all day" : `${shown[i].from} to ${shown[i].to}`) :
              whereWords(shown[i])}</small>` : null}</span>
            ${p.right !== null ? html`<span class="pp-grip r" data-end="to"
              onPointerDown=${(e) => begin(e, i, "right", p)} />` : null}
          </div>`))}
      </div></div>`)}
  </div>`;
}

// A time of day typed as H:MM, stepped by 15 minutes with the arrow keys
export function TimeInput({ value, onChange, label }) {
  const [draft, setDraft] = useState(null);
  const text = draft !== null ? draft : typeof value === "string" ? value : "";
  const bad = draft !== null ? toMin(draft) === null : typeof value === "string" && toMin(value) === null;
  return html`<input class=${"in pp-time" + (bad ? " bad" : "")} aria-label=${label} value=${text} placeholder="6:00"
    onInput=${(e) => {
      const t = e.currentTarget.value;
      setDraft(t);
      if (toMin(t) !== null) onChange(toTime(toMin(t)));
    }}
    onBlur=${() => setDraft(null)}
    onKeyDown=${(e) => {
      if (e.key !== "ArrowUp" && e.key !== "ArrowDown") return;
      e.preventDefault();
      const m = toMin(text);
      setDraft(null);
      onChange(toTime((m === null ? 360 : m) + (e.key === "ArrowUp" ? STEP : -STEP)));
    }} />`;
}
