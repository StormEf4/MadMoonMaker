// The cutscene maker's timeline (README.md, "Cutscenes"): a ruler of seconds with the playhead, and a row a track,
// its head (its picture, its name, hide it from the film, a clip added at the playhead, the track taken out) and its
// lane of clips. A clip is dragged to move it and by an edge to make it longer or shorter, each drag one step of the
// undo, snapped to the playhead, a second's half and the other clips' ends while Snap is on; a double click in a lane
// adds one there. Keys while the timeline has the focus: Delete takes the chosen clip out, the arrows nudge it (a
// frame; with Shift, half a second), Ctrl+D copies it, Home and End go to the film's ends. A pose clip shows its keys
// as diamonds.
import { html, useEffect, useRef, useState } from "../lib/html.js";
import { join } from "../lib/pointer.js";
import { store } from "../store.js";
import { filmOf } from "./puppet.js";
import { Art } from "../ui/art.js";
import { tipProps } from "../ui/tip.js";
import { sfx } from "../ui/sfx.js";
import { FPS, KIND_TIPS, addClip, arr, changeClip, clipAt, clipLabel, clipSeconds, copyClip, lengthOf, newClip, waitsOf,
         whoWords } from "./model.js";

export const HEAD_W = 200;  // px: a track's head
const SNAP_PX = 8;
const MARK_W = 16;          // px: a clip that takes no time (a sound, a jump) drawn as a mark this wide

const clipsOf = (cs) => arr(cs.tracks).flatMap((tr, ti) => arr(tr && tr.clips).map((c, ci) => ({ tr, ti, c, ci })));

function seconds(n) {
  const s = Math.max(0, n);
  const m = Math.floor(s / 60);
  return (m ? `${m}:${(s % 60).toFixed(1).padStart(4, "0")}` : `${s.toFixed(1)}`) + "s";
}
export const timeWords = seconds;

const EYE = html`<svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="M1 8s2.5-5 7-5 7 5 7 5-2.5
  5-7 5-7-5-7-5z" fill="none" stroke="currentColor" stroke-width="1.6"/><circle cx="8" cy="8" r="2.2"
  fill="currentColor"/></svg>`;
const EYE_OFF = html`<svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="M1 8s2.5-5 7-5 7 5 7 5-2.5
  5-7 5-7-5-7-5z" fill="none" stroke="currentColor" stroke-width="1.6" opacity="0.5"/><path d="M2 14 14 2"
  stroke="currentColor" stroke-width="1.8"/></svg>`;
const PLUS = html`<svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><path d="M7 2v10M2 7h10"
  stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>`;
const CROSS = html`<svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><path d="M2 2l8 8M10 2l-8 8"
  stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>`;

export function Timeline({ ptr, cs, project, time, setTime, sel, setSel, zoom, snap, openStudio }) {
  const [drag, setDrag] = useState(null);  // {ti, ci, at, seconds}: a clip as it's being dragged
  const box = useRef(null);
  const length = lengthOf(cs);
  const span = Math.max(length + 3, 10);
  const width = Math.ceil(span * zoom);
  const all = clipsOf(cs);
  const waits = waitsOf(cs);

  // The playhead kept in view as it plays
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const x = HEAD_W + time * zoom;
    if (x < el.scrollLeft + HEAD_W || x > el.scrollLeft + el.clientWidth - 30) {
      el.scrollLeft = Math.max(0, x - HEAD_W - 40);
    }
  }, [time, zoom]);

  const snapTo = (t, skip) => {
    if (!snap) return Math.max(0, Math.round(t * FPS) / FPS);
    const marks = [0, time, length];
    for (const k of all) {
      if (skip && k.ti === skip.ti && k.ci === skip.ci) continue;
      marks.push(clipAt(k.c), clipAt(k.c) + clipSeconds(k.tr.kind, k.c, k.tr));
    }
    let best = null;
    for (const m of marks) if (Math.abs(m - t) * zoom < SNAP_PX && (best === null || Math.abs(m - t) < Math.abs(best - t))) best = m;
    if (best !== null) return Math.max(0, best);
    return Math.max(0, Math.round(t * 10) / 10);
  };

  // Dragging a clip: by its body (moved) or an edge (longer or shorter)
  const grab = (e, k, mode) => {
    if (e.button !== 0) return;
    e.preventDefault();
    e.stopPropagation();
    setSel({ t: k.ti, c: k.ci });
    const x0 = e.clientX, at0 = clipAt(k.c), len0 = clipSeconds(k.tr.kind, k.c, k.tr);
    // (a stop motion film is as long as its pictures: its edges move it)
    if (k.tr.kind === "puppet") mode = "move";
    let cur = { ti: k.ti, ci: k.ci, at: at0, seconds: len0 };
    let moved = false;
    const move = (ev) => {
      const dt = (ev.clientX - x0) / zoom;
      if (!moved && Math.abs(ev.clientX - x0) < 3) return;
      moved = true;
      if (mode === "move") {
        const a = snapTo(at0 + dt, k);
        const b = snapTo(at0 + dt + len0, k);  // (its end may snap instead)
        const at = Math.abs(a - (at0 + dt)) <= Math.abs(b - len0 - (at0 + dt)) ? a : Math.max(0, b - len0);
        cur = { ...cur, at: round1x(at) };
      } else if (mode === "right") {
        const end = snapTo(at0 + len0 + dt, k);
        cur = { ...cur, seconds: round1x(Math.max(0, end - at0)) };
      } else {
        const start = Math.min(snapTo(at0 + dt, k), at0 + len0);
        cur = { ...cur, at: round1x(start), seconds: round1x(at0 + len0 - start) };
      }
      setDrag(cur);
    };
    const up = () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
      setDrag(null);
      if (!moved) return;
      const cptr = join(ptr, "tracks", k.ti, "clips", k.ci);
      const c = store.get(cptr);
      if (c && (cur.at !== clipAt(c) || cur.seconds !== clipSeconds(k.tr.kind, c, k.tr))) {
        changeClip(ptr, k.ti, k.ci, k.tr.kind === "puppet" ? { ...c, at: cur.at } : { ...c, at: cur.at,
          seconds: cur.seconds }, mode === "move" ? "move a clip" : "resize a clip");
        sfx("place");
      }
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
  };

  // The ruler: a press goes there and drags the playhead
  const scrub = (e) => {
    if (e.button !== 0) return;
    const rect = e.currentTarget.getBoundingClientRect();
    const at = (x) => Math.max(0, Math.min(span, (x - rect.left) / zoom));
    setTime(at(e.clientX));
    const move = (ev) => setTime(snap ? snapTo(at(ev.clientX)) : at(ev.clientX));
    const up = () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
  };

  const onKey = (e) => {
    if (e.target.closest("input, textarea, [contenteditable]")) return;
    if (e.key === "Home") {
      setTime(0);
      e.preventDefault();
      return;
    }
    if (e.key === "End") {
      setTime(length);
      e.preventDefault();
      return;
    }
    if (!sel) return;
    const cptr = join(ptr, "tracks", sel.t, "clips", sel.c);
    const c = store.get(cptr);
    if (!c) return;
    if (e.key === "Delete" || e.key === "Backspace") {
      e.preventDefault();
      removeClip(ptr, sel.t, sel.c);
      setSel(null);
      sfx("erase");
    } else if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
      e.preventDefault();
      const step = (e.shiftKey ? 0.5 : 1 / FPS) * (e.key === "ArrowLeft" ? -1 : 1);
      changeClip(ptr, sel.t, sel.c, { ...c, at: round1x(Math.max(0, clipAt(c) + step)) }, "nudge a clip");
    } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "d") {
      e.preventDefault();
      const tr = arr(cs.tracks)[sel.t];
      const ci = copyClip(ptr, sel.t, c, round1x(clipAt(c) + clipSeconds(tr.kind, c, tr)));
      setSel({ t: sel.t, c: ci });
      sfx("place");
    }
  };

  const addAt = (ti, at) => {
    const tr = arr(cs.tracks)[ti];
    const ci = addClip(ptr, ti, newClip(project, cs, tr.kind, at, tr.who || "link"));
    setSel({ t: ti, c: ci });
    sfx("place");
  };

  const ticks = [];
  const step = zoom >= 40 ? 1 : zoom >= 16 ? 2 : 5;
  for (let s = 0; s <= span; s += step) ticks.push(s);
  const halves = zoom >= 50 ? ticks.map((s) => s + 0.5).filter((s) => s < span) : [];

  return html`<div class="ct-tl" ref=${box} tabIndex="0" onKeyDown=${onKey} data-zoom=${zoom}
      aria-label="The timeline">
    <div class="ct-tl-inner" style=${{ width: `${HEAD_W + width}px` }}>
      <div class="ct-ruler-row">
        <div class="ct-corner" style=${{ width: `${HEAD_W}px` }}>${seconds(time)}</div>
        <div class="ct-ruler" style=${{ width: `${width}px` }} onPointerDown=${scrub} data-ruler>
          ${ticks.map((s) => html`<span class="ct-tick" key=${"t" + s} style=${{ left: `${s * zoom}px` }}>${s}s</span>`)}
          ${halves.map((s) => html`<span class="ct-tick half" key=${"h" + s} style=${{ left: `${s * zoom}px` }} />`)}
          <span class="ct-end" style=${{ left: `${length * zoom}px` }} title="The film ends here" />
          ${waits.map((w, i) => html`<span class="ct-wait-flag" key=${"w" + i} style=${{ left: `${w * zoom}px` }}
            title="The film waits here for the player to close the box">A</span>`)}
        </div>
      </div>
      ${arr(cs.tracks).map((tr, ti) => html`<${Track} key=${ti} ptr=${ptr} tr=${tr} ti=${ti} zoom=${zoom} width=${width}
        project=${project} sel=${sel} setSel=${setSel} drag=${drag} grab=${grab} addAt=${addAt} time=${time}
        openStudio=${openStudio} />`)}
      ${arr(cs.tracks).length ? null : html`<div class="ct-no-tracks" style=${{ marginLeft: `${HEAD_W}px` }}>No tracks
        yet: add one below, or start from a recipe.</div>`}
      <div class="ct-playhead" style=${{ left: `${HEAD_W + time * zoom}px` }} aria-hidden="true"><i /></div>
    </div>
  </div>`;
}

// A frame's time in seconds, kept to a twentieth (the game's frames) and short
const round1x = (v) => Math.round(v * FPS) / FPS;

export const removeClip = (ptr, ti, ci) => changeClip(ptr, ti, ci, null, "delete a clip");

function Track({ ptr, tr, ti, zoom, width, project, sel, setSel, drag, grab, addAt, time, openStudio }) {
  const kind = tr.kind;
  const name = kind === "actor" ? whoWords(tr.who || "link") : tr.name || kind;
  const art = kind === "actor" ? ((tr.who || "link") === "link" ? "ct:link" : "ct:person") : `ct:${kind}`;
  const tptr = join(ptr, "tracks", ti);
  return html`<div class=${"ct-track ct-k-" + kind + (tr.muted ? " muted" : "")} data-track=${ti} data-kind=${kind}>
    <div class="ct-th" style=${{ width: `${HEAD_W}px` }} ...${tipProps(KIND_TIPS[kind] || "", "right")}>
      <${Art} name=${art} size=${26} />
      <span class="ct-th-name">${name}<small>${kind === "actor" ? "Moves" : ""}</small></span>
      <button type="button" class="ct-ib" aria-pressed=${!!tr.muted} data-mute=${ti}
        title=${tr.muted ? "Hidden from the film: click to show it" : "Hide this track from the film for now"}
        onClick=${() => {
          store.set(join(tptr, "muted"), !tr.muted, tr.muted ? "show a track" : "hide a track");
          sfx("pick");
        }}>${tr.muted ? EYE_OFF : EYE}</button>
      <button type="button" class="ct-ib" data-add-clip=${ti} title="Add a clip here at the playhead"
        onClick=${() => addAt(ti, time)}>${PLUS}</button>
      <button type="button" class="ct-ib" data-del-track=${ti} title="Take this track out (Undo brings it back)"
        onClick=${() => {
          const list = arr(store.get(join(ptr, "tracks")));
          store.set(join(ptr, "tracks"), list.filter((_, i) => i !== ti), "delete a track");
          setSel(null);
          sfx("erase");
        }}>${CROSS}</button>
    </div>
    <div class="ct-lane" style=${{ width: `${width}px` }} onDblClick=${(e) => {
        if (e.target !== e.currentTarget) return;
        const rect = e.currentTarget.getBoundingClientRect();
        addAt(ti, (e.clientX - rect.left) / zoom);
      }} title="Double-click to add a clip">
      ${arr(tr.clips).map((c, ci) => {
        if (!c) return null;
        const d = drag && drag.ti === ti && drag.ci === ci ? drag : null;
        const at = d ? d.at : clipAt(c), len = d ? d.seconds : clipSeconds(kind, c, tr);
        const w = len * zoom;
        const mark = w < MARK_W;
        const chosen = sel && sel.t === ti && sel.c === ci;
        const k = { tr, ti, c, ci };
        const label = clipLabel(project, kind, c);
        const wait = kind === "words" && c.wait !== false;
        return html`<div key=${ci} class=${"ct-clip" + (chosen ? " on" : "") + (mark ? " mark" : "") + (d ? " dragging" : "")}
          data-clip=${`${ti}/${ci}`} style=${{ left: `${at * zoom - (mark ? MARK_W / 2 : 0)}px`,
                                               width: `${mark ? MARK_W : w}px` }}
          title=${`${label}: from ${seconds(at)} for ${seconds(len)}${wait ? ", then waits for the player" : ""}`}
          onPointerDown=${(e) => grab(e, k, "move")}
          onDblClick=${kind === "puppet" && openStudio ? () => openStudio({ t: ti, c: ci }) : undefined}>
          ${mark ? null : html`<span class="ct-clip-words">${label}</span>`}
          ${!mark && kind === "actor" && c.do === "pose" ? arr(c.keys).map((k, i) => html`<i key=${i} class="ct-clip-key"
            aria-hidden="true" style=${{ left: `${Math.min(100, ((k && k.at) || 0) / Math.max(len, 0.05) * 100)}%` }} />`) :
            null}
          ${!mark && kind === "puppet" ? filmOf(c).starts.map((t, i) => (i ? html`<i key=${i} class="ct-clip-cut"
            aria-hidden="true" style=${{ left: `${t * zoom}px` }} />` : null)) : null}
          ${wait && !mark ? html`<span class="ct-clip-a" aria-label="waits">A</span>` : null}
          ${mark || kind === "puppet" ? null : html`<span class="ct-edge l" onPointerDown=${(e) => grab(e, k, "left")} />
            <span class="ct-edge r" onPointerDown=${(e) => grab(e, k, "right")} />`}
        </div>`;
      })}
    </div>
  </div>`;
}

