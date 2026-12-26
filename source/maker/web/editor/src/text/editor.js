// MessageEditor: one message of the project's text, typed with buttons that put in its marks (a colour, a new box,
// choices, a button's glyph, Link's name, a pause...) so the maker never types a mark, its preview beside it as the
// game draws it (preview.js), and each problem as it's typed, at its line, the first in makerkit's own words (layout.js
// reads the message as makerkit's check does, so the editor never disagrees with the build).
//
//   html`<${MessageEditor} name="greeting" text=${text} box="plain" manifest=${manifest}
//          onChange=${(text) => ...} onBoxChange=${(box) => ...} />`
// onChange gets the whole new text; onBoxChange (optional: without it the box isn't offered) the box's name.
import { html, useMemo, useRef, useLayoutEffect, useState } from "../lib/html.js";
import { layoutMessage, BOX_NAMES, COLORS, BUTTONS, LINES_MAX, BYTES_MAX } from "./layout.js";
import { MessagePreview, TEXT_RGB } from "./preview.js";

const BOX_WORDS = { plain: "Plain", tatl: "Tatl's", sign: "Sign", top: "Plain, at the top",
  bottom: "Plain, at the bottom", title: "Title card" };
const COLOR_WORDS = { white: "White (back to white)", red: "Red", green: "Green", blue: "Blue", yellow: "Yellow",
  lightblue: "Light blue", pink: "Pink", silver: "Silver", orange: "Orange" };
// The marks' buttons: [its mark, its label, its title, what it puts in]; then those of a number: [its mark, its label,
// its title, the most it takes]
const LINE_MARKS = [
  ["newline", "New line", "A new line (Enter)", "\n"],
  ["break", "New box", "A new box: the maker presses A for it", "{break}"],
  ["two-choice", "Two choices", "Two choices: the box's last two lines", "{two-choice}"],
  ["three-choice", "Three choices", "Three choices: the box's last three lines", "{three-choice}"],
];
const NUMBER_MARKS = [
  ["delay", "Pause", "Wait this many frames", 0xffff],
  ["break-delayed", "Box after", "A new box by itself after this many frames", 0xffff],
  ["fade", "Fade", "The box closes by itself after this many frames", 0xffff],
  ["sfx", "Sound", "Play a sound (the game's sound number)", 0xffff],
  ["shift", "Shift", "Move the pen this many pixels", 0xff],
];
const BUTTON_WORDS = { A: "A", B: "B", C: "C", L: "L", R: "R", Z: "Z", "C-up": "C up", "C-down": "C down",
  "C-left": "C left", "C-right": "C right", target: "Z target", stick: "Control stick" };

const CSS = `
.me { display: grid; grid-template-columns: minmax(320px, 1fr) auto; gap: 12px; align-items: start;
  font: 13px/1.4 var(--font, system-ui); color: var(--ink, #1d2330); }
.me-left { display: flex; flex-direction: column; gap: 8px; min-width: 0; }
.me-bar { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
.me-group { display: flex; gap: 2px; align-items: center; padding: 2px; border-radius: 6px;
  background: var(--sunk, #eef1f5); }
.me-bar button, .me-bar select, .me-bar input { font: inherit; font-size: 12px; border: 1px solid var(--line, #c9d0da);
  background: var(--panel, #fff); color: inherit; border-radius: 4px; padding: 2px 7px; cursor: pointer; }
.me-bar button:hover { border-color: var(--accent, #3b6fd8); }
.me-bar input[type=number] { width: 58px; cursor: text; }
.me-swatch { width: 20px; height: 20px; padding: 0 !important; }
.me-input { display: grid; grid-template-columns: 76px 1fr; border: 1px solid var(--line, #c9d0da); border-radius: 6px;
  overflow: hidden; background: var(--panel, #fff); }
.me-gutter, .me-backdrop, .me-area textarea { padding: 8px 0; margin: 0;
  font: 13px/20px ui-monospace, "DejaVu Sans Mono", Menlo, Consolas, monospace; }
.me-gutter { overflow: hidden; background: var(--sunk, #f3f5f8); color: var(--ink-3, #6b7585);
  border-right: 1px solid var(--line, #c9d0da); font-size: 11px; height: 260px; }
.me-row { height: 20px; padding: 0 6px; display: flex; justify-content: space-between; white-space: nowrap; }
.me-row.me-bad { background: #ffe1dc; color: #b3261e; font-weight: 600; }
.me-area { position: relative; height: 276px; }
.me-backdrop { position: absolute; inset: 0; overflow: hidden; white-space: pre; color: transparent;
  padding-left: 8px; padding-right: 8px; pointer-events: none; }
.me-backdrop mark { color: transparent; background: rgba(255,80,60,0.28); border-bottom: 2px solid #e0442e; }
.me-backdrop mark.me-mark { background: rgba(80,130,255,0.14); border-bottom: none; }
.me-area textarea { position: absolute; inset: 0; width: 100%; height: 100%; box-sizing: border-box; resize: none;
  border: 0; outline: none; background: transparent; color: inherit; padding-left: 8px; padding-right: 8px;
  white-space: pre; overflow: auto; caret-color: var(--accent, #3b6fd8); }
.me-status { color: var(--ink-3, #6b7585); font-size: 12px; }
.me-problems { display: flex; flex-direction: column; gap: 4px; }
.me-problem { border-left: 3px solid #e0442e; background: #fff1ee; padding: 4px 8px; border-radius: 0 4px 4px 0;
  cursor: pointer; }
.me-problem small { display: block; color: #8a4a40; }
.me-ok { color: #2d7a3a; font-size: 12px; }
`;
let styled = false;
function style() {
  if (styled || typeof document === "undefined") return;
  styled = true;
  const el = document.createElement("style");
  el.dataset.part = "text-editor";
  el.textContent = CSS;
  document.head.appendChild(el);
}

// The row of the text (its \n's before) an offset is on
const rowOf = (starts, at) => {
  let lo = 0;
  let hi = starts.length - 1;
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1;
    if (starts[mid] <= at) lo = mid;
    else hi = mid - 1;
  }
  return lo;
};

// What a problem says to the maker (makerkit's own words under it)
function words(p, lay, row, text) {
  if (p.code === "text-width") {
    const line = lay.lines[p.number];
    return `Line ${row + 1} is ${line.width} wide: a ${lay.box} box takes ${lay.lineMax}. Break it with a new line.`;
  }
  if (p.code === "text-lines") {
    return `Box ${p.box + 1} has ${lay.boxes[p.box].lines.length} lines from line ${row + 1}: a box takes ` +
      `${LINES_MAX}. Start a new box.`;
  }
  const what = text.slice(p.start, p.end);
  if (p.code === "text-letter") return `Line ${row + 1}: \u201c${what}\u201d isn't in the game's font.`;
  if (p.code === "text-mark") return `Line ${row + 1}: ${what} isn't a mark the game reads.`;
  if (p.code === "text-choices") return `The choices are the last lines of their box: it needs more lines.`;
  if (p.code === "text-long") return `The message is ${lay.size} bytes: the game takes ${BYTES_MAX}.`;
  return p.message;
}

export function MessageEditor({ name, text: given, box = "plain", manifest, onChange, onBoxChange, scale = 2 }) {
  style();
  const text = typeof given === "string" ? given : "";
  const area = useRef(null);
  const gutter = useRef(null);
  const backdrop = useRef(null);
  const caret = useRef(null);
  const [num, setNum] = useState(20);
  const lay = useMemo(() => layoutMessage(text, manifest, box, { name }), [text, manifest, box, name]);

  const starts = useMemo(() => {
    const s = [0];
    for (let i = text.indexOf("\n"); i >= 0; i = text.indexOf("\n", i + 1)) s.push(i + 1);
    return s;
  }, [text]);
  const rows = useMemo(() => {
    // Each row of the text: the game's lines that start in it (box and line), its widest, and whether one is wrong
    const out = starts.map(() => ({ lines: [], width: 0, bad: false }));
    for (const l of lay.lines) {
      const r = out[rowOf(starts, l.start)];
      r.lines.push(l);
      r.width = Math.max(r.width, l.width);
      if (l.over || l.past) r.bad = true;
    }
    for (const p of lay.problems) out[rowOf(starts, p.start)].bad = true;
    return out;
  }, [lay, starts]);
  const marks = useMemo(() => {
    // The backdrop's marked stretches: what's past the box's most, letters and marks the game hasn't, lines past four
    const ranges = [];
    for (const l of lay.lines) {
      if (l.over && l.overAt !== null) ranges.push([l.overAt, l.end, "bad"]);
      if (l.past) ranges.push([l.start, l.end, "bad"]);
      for (const it of l.items) {
        if (it.kind === "bad") ranges.push([it.start, it.end, "bad"]);
        else if (it.kind !== "char") ranges.push([it.start, it.end, "mark"]);
      }
    }
    ranges.sort((a, b) => a[0] - b[0] || b[1] - a[1]);
    const parts = [];
    let at = 0;
    for (const [s, e, kind] of ranges) {
      if (e <= at) continue;
      const from = Math.max(s, at);
      if (from > at) parts.push(text.slice(at, from));
      parts.push(html`<mark class=${kind === "mark" ? "me-mark" : ""}>${text.slice(from, e)}</mark>`);
      at = e;
    }
    parts.push(text.slice(at) + "\n");
    return parts;
  }, [lay, text]);

  useLayoutEffect(() => {
    const ta = area.current;
    if (caret.current && ta) {
      const [s, e] = caret.current;
      caret.current = null;
      ta.focus();
      ta.setSelectionRange(s, e);
    }
    scrolled();
  }, [text]);

  function scrolled() {
    const ta = area.current;
    if (!ta) return;
    if (backdrop.current) {
      backdrop.current.scrollTop = ta.scrollTop;
      backdrop.current.scrollLeft = ta.scrollLeft;
    }
    if (gutter.current) gutter.current.scrollTop = ta.scrollTop;
  }

  // Put a mark in at the caret (before and after the selection, when it's a pair), the caret after it
  function put(before, after = null) {
    const ta = area.current;
    const s = ta ? ta.selectionStart : text.length;
    const e = ta ? ta.selectionEnd : text.length;
    const next = text.slice(0, s) + before + text.slice(s, e) + (after || "") + text.slice(e);
    caret.current = after !== null ? [s + before.length, e + before.length] : [s + before.length, s + before.length];
    if (onChange) onChange(next);
  }
  const n = () => Math.max(0, Math.min(0xffff, Math.trunc(Number(num) || 0)));

  function goTo(p) {
    const ta = area.current;
    if (!ta) return;
    ta.focus();
    ta.setSelectionRange(p.start, p.end);
  }

  const widest = lay.lines.reduce((m, l) => Math.max(m, l.width), 0);
  return html`<div class="me" data-name=${name}>
    <div class="me-left">
      <div class="me-bar">
        ${onBoxChange ? html`<label class="me-group">Box <select data-field="box" value=${box}
            onChange=${(e) => onBoxChange(e.target.value)}>
          ${BOX_NAMES.map((b) => html`<option value=${b}>${BOX_WORDS[b]}</option>`)}</select></label>` : null}
        <span class="me-group" title="Colour: the selection, or what's typed next">
          ${COLORS.map((c, i) => html`<button class="me-swatch" data-mark=${c} title=${COLOR_WORDS[c]}
            style=${{ background: `rgb(${TEXT_RGB[i].join(",")})` }}
            onClick=${() => (c === "white" ? put("{/}") : put(`{${c}}`, "{/}"))}></button>`)}
        </span>
        <span class="me-group">
          ${LINE_MARKS.map(([mark, label, title, code]) => html`<button data-mark=${mark} title=${title}
            onClick=${() => put(code)}>${label}</button>`)}
        </span>
        <span class="me-group">
          <select data-mark="button" value="" title="A button's glyph"
            onChange=${(e) => { if (e.target.value) put(`{${e.target.value}}`); e.target.value = ""; }}>
            <option value="">Button\u2026</option>
            ${BUTTONS.map((b) => html`<option value=${b}>${BUTTON_WORDS[b]}</option>`)}
          </select>
          <button data-mark="name" title="Link's name (the file's)" onClick=${() => put("{name}")}>Link's name</button>
        </span>
        <span class="me-group">
          <input type="number" min="0" max="65535" value=${num} data-field="number"
            onInput=${(e) => setNum(e.target.value)}
            title="Frames (a pause, a fade, a box's wait), a sound's number or a shift's pixels" />
          ${NUMBER_MARKS.map(([mark, label, title, most]) => html`<button data-mark=${mark}
            title=${`${title} (up to ${most})`}
            onClick=${() => put(`{${mark}:${Math.min(most, n())}}`)}>${label}</button>`)}
          <button data-mark="quick" title="Print at once (the selection, or from here)"
            onClick=${() => put("{quick}", "{/quick}")}>Quick</button>
          <button data-mark="persistent" title="The box stays until the talk moves it on"
            onClick=${() => put("{persistent}")}>Stays</button>
        </span>
      </div>
      <div class="me-input">
        <div class="me-gutter" ref=${gutter}>
          ${rows.map((r, i) => html`<div class=${"me-row" + (r.bad ? " me-bad" : "")} data-row=${i + 1}
              data-width=${r.width} title=${r.lines.map((l) => `box ${l.box + 1}, line ${l.index + 1}: ` +
                `${l.width} of ${lay.lineMax}`).join("\n")}>
            <span>${r.lines.length ? `${r.lines[0].box + 1}\u00b7${r.lines[0].index + 1}` : ""}</span>
            <span>${r.lines.length ? r.width : ""}</span></div>`)}
        </div>
        <div class="me-area">
          <div class="me-backdrop" ref=${backdrop} aria-hidden="true">${marks}</div>
          <textarea ref=${area} value=${text} wrap="off" spellcheck=${false} data-field="text"
            onInput=${(e) => onChange && onChange(e.target.value)} onScroll=${scrolled}></textarea>
        </div>
      </div>
      <div class="me-status" data-boxes=${lay.boxes.length} data-size=${lay.size}>
        ${`${lay.boxes.length} box${lay.boxes.length === 1 ? "" : "es"} \u00b7 its widest line ${widest} of ` +
          `${lay.lineMax} \u00b7 ${lay.size} bytes of ${BYTES_MAX}`}</div>
      <div class="me-problems">
        ${lay.problems.length ? lay.problems.map((p, i) => {
          const row = rowOf(starts, p.start);
          return html`<div class="me-problem" data-code=${p.code} data-row=${row + 1} data-first=${i === 0}
              onClick=${() => goTo(p)}>${words(p, lay, row, text)}<small>${p.message}</small></div>`;
        }) : html`<div class="me-ok">The game takes it as it is.</div>`}
      </div>
    </div>
    <${MessagePreview} text=${text} box=${box} manifest=${manifest} name=${name} layout=${lay} scale=${scale} />
  </div>`;
}
