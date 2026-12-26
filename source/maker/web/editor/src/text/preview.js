// MessagePreview: a project's message drawn in the game's box, as the game draws it and at the widths makerkit's check
// reads (layout.js): its boxes one after another with their numbers, each line at its place, the colours, the buttons'
// glyphs, Link's name at its widest, choices with their arrow, pauses, waits and sounds as small marks, the box's most
// as a faint line, and what's past it marked. The letters are a close web font, each in its own width's cell (the
// widths are what matter: the game's font isn't in the editor).
//
//   html`<${MessagePreview} text=${text} box="plain" manifest=${manifest} />`   (name: the message's, for its words;
//   layout: one layoutMessage already made of the same text, so it isn't made twice; scale: screen pixels a game pixel)
import { html, useMemo } from "../lib/html.js";
import { layoutMessage, LINES_MAX } from "./layout.js";

// The game's text colours in a box (z_message_nes.c, sColorsNormalNES), white first; the buttons' (sColorsButtonsNES
// by sButtonColorIndicesNES): A blue, B green, C yellow, L R Z silver
export const TEXT_RGB = [[255, 255, 255], [255, 60, 60], [70, 255, 80], [80, 90, 255], [255, 255, 50], [80, 150, 255],
  [255, 150, 180], [170, 170, 170], [255, 130, 30]];
// ...and on a signpost's wood (type 1: D_801D07DC), white first
export const WOOD_TEXT_RGB = [[255, 255, 255], [255, 120, 0], [70, 255, 80], [80, 110, 255], [255, 255, 30], [90, 180, 255],
  [210, 100, 255], [170, 170, 170], [255, 130, 30]];
export const BUTTON_RGB = { A: [80, 90, 255], B: [70, 255, 80], L: [180, 180, 200], R: [180, 180, 200], Z: [180, 180, 200],
  target: [180, 180, 200], stick: [180, 180, 200] };
export const BUTTON_TEXT = { "C-up": "\u25b2", "C-down": "\u25bc", "C-left": "\u25c0", "C-right": "\u25b6", target: "\u25ce",
  stick: "\u271a" };
const rgb = (c) => `rgb(${c[0]},${c[1]},${c[2]})`;

// The box (z_message.c): 256 by 64 at x 34, its lines from x 65 (31 in), 12 apart, the first 22, 14 or 6 down for one,
// two or more lines; its colour by type (Message_SetTextboxColor: black, or a dark blue for types 2 and 8, alpha 170;
// a signpost's wood, type 1, alpha 230); type C, a scene's title card, has none
export const BOX_W = 256;
export const BOX_H = 64;
export const PEN_X = 31;
export const LINE_H = 12;
const firstLine = (n) => (n <= 1 ? 22 : n === 2 ? 14 : 6);
const BOX_LOOK = {
  0: { bg: "rgba(0,0,0,0.667)" },
  1: { bg: "rgba(70,50,30,0.902)" },
  2: { bg: "rgba(0,10,50,0.667)" },
  8: { bg: "rgba(0,10,50,0.667)" },
  12: { bg: null },
};
const BOX_LABEL = { plain: "", tatl: "Tatl", sign: "sign", top: "top of the screen", bottom: "bottom of the screen",
  title: "title card" };
const MARK_TEXT = { delay: "\u23f8", fade: "\u25d0", "fade-skippable": "\u25d1", sfx: "\u266a", quick: "\u00bb",
  "/quick": "\u00ab", persistent: "\u2691", "break-delayed": "\u23f1" };
const MARK_TITLE = { delay: "waits", fade: "closes itself after", "fade-skippable": "closes itself (skippable) after",
  sfx: "plays sound", quick: "prints at once from here", "/quick": "prints letter by letter again",
  persistent: "stays open", "break-delayed": "a new box after", "two-choice": "two choices: its box's last two lines",
  "three-choice": "three choices: its box's last three lines" };

const CSS = `
.mp { display: flex; flex-direction: column; gap: calc(var(--mp-s) * 10px); padding: calc(var(--mp-s) * 8px);
  background: linear-gradient(160deg, #3d5a4a, #24372f 55%, #1b2833); border-radius: 6px; width: max-content;
  overflow: hidden;
  font-family: "Nunito", "Trebuchet MS", "Segoe UI", "DejaVu Sans", Verdana, sans-serif; }
.mp-head { display: flex; justify-content: space-between; color: #cfe3d8; font: 600 11px/1.2 system-ui, sans-serif;
  margin-bottom: 3px; }
.mp-head .mp-warn { color: #ffb3a8; }
.mp-box { position: relative; width: calc(var(--mp-s) * ${BOX_W}px); height: calc(var(--mp-s) * ${BOX_H}px);
  border-radius: calc(var(--mp-s) * 9px); }
.mp-box.mp-none { outline: 1px dashed rgba(255,255,255,0.25); }
.mp-box.mp-past { height: auto; min-height: calc(var(--mp-s) * ${BOX_H}px); }
.mp-limit { position: absolute; top: 4%; bottom: 4%; border-left: 1px dashed rgba(255,255,255,0.22); }
.mp-line { position: absolute; left: 0; right: 0; height: calc(var(--mp-s) * ${LINE_H}px); }
.mp-line.mp-over::after { content: ""; position: absolute; top: 0; bottom: 0; right: calc(var(--mp-s) * -6px);
  width: calc(var(--mp-s) * 3px); background: #ff5a4a; border-radius: 2px; }
.mp-line.mp-pastline { background: rgba(255,60,40,0.18); }
.mp-i { position: absolute; top: 0; height: 100%; display: flex; align-items: center; justify-content: center;
  white-space: pre; font-size: calc(var(--mp-s) * 10.5px); line-height: 1; font-weight: 600;
  text-shadow: calc(var(--mp-s) * 0.6px) calc(var(--mp-s) * 0.6px) 0 rgba(0,0,0,0.55); }
.mp-i.mp-out { background: rgba(255,60,40,0.35); }
.mp-glyph span { display: inline-flex; align-items: center; justify-content: center; border-radius: 50%;
  width: calc(var(--mp-s) * 10.5px); height: calc(var(--mp-s) * 10.5px); font-size: calc(var(--mp-s) * 7px);
  color: #10141c; text-shadow: none; }
.mp-name { border-bottom: 1px dotted rgba(255,255,255,0.6); }
.mp-shift { border-bottom: 1px solid rgba(255,255,255,0.25); }
.mp-mark { position: absolute; top: calc(var(--mp-s) * -4px); transform: translateX(-50%); z-index: 1;
  font: 700 calc(var(--mp-s) * 5px)/1.15 system-ui, sans-serif; color: #10141c; background: #9fd7ff;
  padding: 0 calc(var(--mp-s) * 1px); border-radius: 3px; white-space: nowrap; opacity: 0.92; }
.mp-mark.mp-bad { background: #ff7a6a; }
.mp-arrow { position: absolute; left: calc(var(--mp-s) * 17px); font-size: calc(var(--mp-s) * 8px);
  color: #7fb6ff; top: 0; height: 100%; display: flex; align-items: center; }
.mp-arrow.mp-dim { opacity: 0.35; }
.mp-end { position: absolute; right: calc(var(--mp-s) * 10px); bottom: calc(var(--mp-s) * 4px);
  font-size: calc(var(--mp-s) * 6px); color: #6fdc7a; }
`;
let styled = false;
function style() {
  if (styled || typeof document === "undefined") return;
  styled = true;
  const el = document.createElement("style");
  el.dataset.part = "text-preview";
  el.textContent = CSS;
  document.head.appendChild(el);
}

function Item({ it, max, palette }) {
  const left = `calc(var(--mp-s) * ${PEN_X + it.x}px)`;
  const width = `calc(var(--mp-s) * ${it.w}px)`;
  const out = max && it.x + it.w > max ? " mp-out" : "";
  const colours = palette || TEXT_RGB;
  const color = rgb(colours[it.color] || colours[0]);
  if (it.kind === "char") {
    return html`<span class=${"mp-i" + out} style=${{ left, width, color }} data-x=${it.x}>${it.ch}</span>`;
  }
  if (it.kind === "glyph") {
    const c = BUTTON_RGB[it.key] || [255, 255, 50];
    return html`<span class=${"mp-i mp-glyph" + out} style=${{ left, width }} data-x=${it.x}
        title=${`the ${it.key} button`}>
      <span style=${{ background: rgb(c) }}>${BUTTON_TEXT[it.key] || it.key}</span></span>`;
  }
  if (it.kind === "name") {
    return html`<span class=${"mp-i mp-name" + out} style=${{ left, width, color }} data-x=${it.x}
      title="Link's name, as wide as its widest (8 letters)">Link</span>`;
  }
  if (it.kind === "shift") {
    return html`<span class=${"mp-i mp-shift" + out} style=${{ left, width }} data-x=${it.x}
      title=${`the pen moves ${it.arg}`}></span>`;
  }
  if (it.kind === "bad") {
    return html`<span class="mp-mark mp-bad" style=${{ left }} title="not a mark the game has">${it.text}</span>`;
  }
  if (["color", "break", "two-choice", "three-choice"].includes(it.key)) return null; // (shown otherwise)
  const text = (MARK_TEXT[it.key] || it.key) + (it.arg !== undefined ? String(it.arg) : "");
  const unit = it.key === "sfx" ? "" : " frames";
  const title = `${MARK_TITLE[it.key] || it.key}${it.arg !== undefined ? ` ${it.arg}${unit}` : ""}`;
  return html`<span class="mp-mark" style=${{ left }} title=${title} data-mark=${it.key}>${text}</span>`;
}

function Box({ b, count, layout, last }) {
  const look = BOX_LOOK[layout.type] || BOX_LOOK[0];
  const shown = Math.min(b.lines.length, LINES_MAX);
  const top0 = firstLine(shown);
  const past = b.lines.length > LINES_MAX;
  const over = b.lines.some((l) => l.over) || past;
  const label = BOX_LABEL[layout.box] || "";
  return html`<div class="mp-boxwrap" data-box=${b.index} data-count=${count}>
    <div class="mp-head"><span>Box ${b.index + 1} of ${count}${label ? ` \u00b7 ${label}` : ""}</span>
      ${over ? html`<span class="mp-warn">${past ? `${b.lines.length} lines: ${LINES_MAX} fit`
        : "a line too wide"}</span>`
        : null}</div>
    <div class=${"mp-box" + (look.bg ? "" : " mp-none") + (past ? " mp-past" : "")}
      style=${{ background: look.bg || "transparent",
        ...(past ? { height: `calc(var(--mp-s) * ${top0 + b.lines.length * LINE_H + 6}px)` } : {}) }}>
      ${layout.lineMax ? html`<div class="mp-limit" style=${{ left: `calc(var(--mp-s) * ${PEN_X + layout.lineMax}px)` }}
        title=${`the box's most: ${layout.lineMax}`}></div>` : null}
      ${b.lines.map((l) => {
        const choiceAt = b.choice ? b.lines.length - b.choice : -1;
        const isChoice = b.choice && l.index >= choiceAt;
        return html`<div class=${"mp-line" + (l.over ? " mp-over" : "") + (l.past ? " mp-pastline" : "")}
            style=${{ top: `calc(var(--mp-s) * ${top0 + l.index * LINE_H}px)` }} data-line=${l.number}
            data-width=${l.width}>
          ${isChoice ? html`<span class=${"mp-arrow" + (l.index === choiceAt ? "" : " mp-dim")}>\u25b6</span>` : null}
          ${l.items.map((it) => html`<${Item} it=${it} max=${layout.lineMax}
            palette=${layout.type === 1 ? WOOD_TEXT_RGB : TEXT_RGB} />`)}
        </div>`;
      })}
      ${b.choice || !look.bg ? null : html`<span class="mp-end"
        title=${last ? "the talk's end" : "the next box"}>${last ? "\u25a0" : "\u25bc"}</span>`}
    </div>
  </div>`;
}

export function MessagePreview({ text, box = "plain", manifest, name, layout, scale = 2 }) {
  style();
  const lay = useMemo(() => layout || layoutMessage(text || "", manifest, box, { name }),
    [layout, text, manifest, box, name]);
  return html`<div class="mp" style=${{ "--mp-s": scale }} data-boxes=${lay.boxes.length}
      data-type=${lay.type}>
    ${lay.boxes.map((b, i) => html`<${Box} key=${i} b=${b} count=${lay.boxes.length} layout=${lay}
      last=${i === lay.boxes.length - 1} />`)}
  </div>`;
}
