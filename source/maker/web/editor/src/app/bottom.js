// The bottom: Problems (each error and warning where it is; a click goes there and marks the field) and the Meter
// (each room's heap and object space as bars, with the meter's own warnings).
import { html, useState } from "../lib/html.js";
import { parent } from "../lib/pointer.js";
import { useCheck, useMeter } from "../checks.js";
import { navigate } from "../nav.js";
import { store } from "../store.js";
import { Icon, Tabs } from "../ui/index.js";
import { nodeAt } from "./outline.js";

// Where a problem is: the nearest thing of its own above its pointer (shown), and the field (marked)
export function goTo(path) {
  let at = path || "";
  while (at !== "" && !nodeAt(at, store.project)) at = parent(at);
  navigate(at, { focus: path || "" });
}

function ProblemRow({ d }) {
  return html`<li class=${"p-row " + d.level}>
    <button type="button" onClick=${() => goTo(d.path)} data-path=${d.path}>
      <${Icon} name=${d.level === "error" ? "error" : "warn"} size=${14} />
      <span class="p-where">${d.place || d.path || "the project"}</span>
      <span class="p-what">${d.message}</span>
    </button></li>`;
}

function Problems({ check }) {
  const res = check.result;
  if (!res) return html`<p class="quiet">${check.running ? "Checking the project..." : "Waiting for makerkit..."}</p>`;
  const all = (res.diagnostics || []).filter((d) => !(d.code || "").startsWith("meter."));
  if (!all.length && res.ok) return html`<p class="quiet good"><${Icon} name="ok" /> No problems: it can be built.</p>`;
  return html`${res.internal ? html`<p class="p-internal">${res.error}</p>` : null}
    <ul class="p-list">${all.map((d, i) => html`<${ProblemRow} key=${i} d=${d} />`)}</ul>`;
}

const pct = (m) => (m && typeof m.share === "number" ? Math.round(m.share * 100) + "%" : "?");
const kb = (n) => (typeof n === "number" ? (n / 1024).toFixed(0) + " KB" : "?");

function Bar({ m, label, warn, what }) {
  const share = m && typeof m.share === "number" ? m.share : 0;
  const level = share > 1 ? "over" : share > warn ? "high" : "fine";
  return html`<div class=${"m-bar " + level} title=${`${what}: ${kb(m && m.used)} of ${kb(m && m.limit)}`}>
    <span class="m-name">${label}</span>
    <span class="m-track"><span class="m-fill" style=${`width:${Math.min(100, share * 100).toFixed(1)}%`} />
      <span class="m-tick" style=${`left:${warn * 100}%`} /></span>
    <span class="m-pct">${pct(m)}</span></div>`;
}

function Meter({ meter }) {
  const { measures, diagnostics } = meter;
  if (!measures) return html`<p class="quiet">The meter shows each room's memory once the project is checked.</p>`;
  const warn = measures.warn_share || 0.8;
  const scenes = measures.scenes || [];
  return html`<div class="meter">
    ${diagnostics.length ? html`<ul class="p-list">${diagnostics.map((d, i) => html`<${ProblemRow} key=${i} d=${d} />`)}
      </ul>` : null}
    <div class="m-scenes">${scenes.map((s, si) => html`<div class="m-scene" key=${si}>
      <h3>${s.name}</h3>
      ${(s.rooms || []).map((r, ri) => html`<div class="m-room" key=${ri} data-room=${s.name + "/" + r.name}>
        <span class="m-room-name">${r.name}</span>
        <${Bar} m=${r.heap_door || r.heap} label="heap" warn=${warn}
          what=${r.heap_door ? "the actors' heap, with the room through its worst door" : "the actors' heap"} />
        <${Bar} m=${r.objects} label="objects" warn=${warn} what="the object space" />
      </div>`)}</div>`)}</div>
  </div>`;
}

// With nothing to say (no problems, the Problems tab shown), the panel is its head alone and says so there: the
// middle gets the height. A problem, or the Meter, opens it to its full height again
export function Bottom() {
  const [tab, setTab] = useState("problems");
  const [open, setOpen] = useState(true);
  const check = useCheck();
  const meter = useMeter();
  const all = (check.result && check.result.diagnostics) || [];
  const shown = all.filter((d) => !(d.code || "").startsWith("meter."));
  const rooms = ((meter.measures && meter.measures.scenes) || []).reduce((n, s) => n + (s.rooms || []).length, 0);
  const calm = tab === "problems" && !!check.result && check.result.ok && !check.result.internal && !shown.length;
  const full = open && !calm;
  return html`<section class=${"bottom" + (full ? "" : " shut") + (calm ? " calm" : "")}
    aria-label="problems and the meter">
    <header class="bottom-head">
      <${Tabs} value=${tab} onChange=${(t) => {
        setTab(t);
        setOpen(true);
      }} tabs=${[{ id: "problems", label: "Problems", badge: shown.length || null },
                 { id: "meter", label: "Meter", badge: meter.diagnostics.length || (rooms ? rooms + (rooms === 1 ? " room" : " rooms") : null) }]} />
      ${calm ? html`<span class="bottom-calm" data-calm="good"><${Icon} name="ok" />No problems: it can be built.</span>` :
        null}
      <span class="bottom-state">${check.running ? "checking..." : check.waiting ? "" : check.result ?
        `checked in ${(check.ms / 1000).toFixed(2)} s` : ""}</span>
      ${calm ? null : html`<button type="button" class="btn btn-plain btn-icon" title=${open ? "Hide" : "Show"}
        aria-label=${open ? "Hide the panel" : "Show the panel"} onClick=${() => setOpen(!open)}><${Icon}
        name=${open ? "down" : "up"} /></button>`}
    </header>
    ${full ? html`<div class="bottom-body">${tab === "problems" ? html`<${Problems} check=${check} />` :
      html`<${Meter} meter=${meter} />`}</div>` : null}
  </section>`;
}
