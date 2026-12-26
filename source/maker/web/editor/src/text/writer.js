// BoxWriter: a message's words written in place, in a box drawn as the game's (simple mode, EASY.md: "words written in
// the game's box"). The maker types the words themselves; colours, the buttons' pictures, Link's name and a new box
// come from a small toolbar of pictures, so no mark ({red}, {A}, {break}) is ever shown or typed. The words are kept
// as the format's text all the same: parseWords and writeWords read and write it, and a mark the writer doesn't make
// (a pause, a sound, the choices' mark) is kept where it is as a small tag.
//
//   html`<${BoxWriter} text=${words} onChange=${(text) => ...} box="plain" manifest=${manifest} />`
// full: the whole message, when `text` is a part of it (a question's words before its answers): its problems are the
// whole's. onDone: Escape, or the toolbar's Done. A run of typing is one step of the undo (the store joins it).
import { html, useLayoutEffect, useMemo, useRef, useState } from "../lib/html.js";
import { Art } from "../ui/art.js";
import { sfx } from "../ui/sfx.js";
import { BUTTONS, COLORS, layoutMessage } from "./layout.js";
import { BUTTON_RGB, BUTTON_TEXT, TEXT_RGB, WOOD_TEXT_RGB } from "./preview.js";
import "./art.js";

const TOKEN = /\{([^{}]*)\}/g;
const GLYPHS = new Set(BUTTONS);
const rgb = (c) => `rgb(${c[0]},${c[1]},${c[2]})`;

// The text as pieces: {k: "ch", ch, c} | {k: "nl"} | {k: "box"} | {k: "glyph", key, c} | {k: "name", c} |
// {k: "keep", mark}; c a colour's index (COLORS), which a new box sets back to white as the game does
export function parseWords(text) {
  const out = [];
  const t = typeof text === "string" ? text : "";
  let c = 0, last = 0, m;
  const chars = (s) => {
    for (let i = 0; i < s.length; i++) out.push(s[i] === "\n" ? { k: "nl" } : { k: "ch", ch: s[i], c });
  };
  TOKEN.lastIndex = 0;
  while ((m = TOKEN.exec(t))) {
    chars(t.slice(last, m.index));
    last = TOKEN.lastIndex;
    const mark = m[1];
    if (COLORS.includes(mark)) c = COLORS.indexOf(mark);
    else if (mark === "/") c = 0;
    else if (mark === "break") {
      out.push({ k: "box" });
      c = 0;
    } else if (GLYPHS.has(mark)) out.push({ k: "glyph", key: mark, c });
    else if (mark === "name") out.push({ k: "name", c });
    else {
      out.push({ k: "keep", mark: m[0] });
      if (/^break-delayed/.test(mark)) c = 0;
    }
  }
  chars(t.slice(last));
  return out;
}

export function writeWords(pieces) {
  let out = "", cur = 0;
  for (const p of pieces) {
    if (p.k === "ch" || p.k === "glyph" || p.k === "name") {
      const c = p.c || 0;
      if (c !== cur) {
        out += c ? `{${COLORS[c]}}` : "{/}";
        cur = c;
      }
      out += p.k === "ch" ? p.ch : p.k === "name" ? "{name}" : `{${p.key}}`;
    } else if (p.k === "nl") out += "\n";
    else if (p.k === "box") {
      out += "{break}";
      cur = 0;
    } else if (p.k === "keep") {
      out += p.mark;
      if (/^\{break-delayed/.test(p.mark)) cur = 0;
    }
  }
  return out;
}

const KEEP_WORDS = [[/^\{(delay|fade|fade-skippable):/, "\u23f8", "a pause"], [/^\{sfx:/, "\u266a", "a sound"],
  [/^\{(two|three)-choice\}/, "\u25b6", "the answers start here"], [/^\{quick\}/, "\u00bb", "printed at once"],
  [/^\{\/quick\}/, "\u00ab", "letter by letter again"], [/^\{persistent\}/, "\u2691", "the box stays open"],
  [/^\{break-delayed/, "\u23f1", "a new box after a wait"], [/^\{shift:/, "\u2194", "a little space"]];

// ------------------------------------------------------------------------------------------------- the box's DOM
function chip(p, palette) {
  const el = document.createElement("span");
  el.contentEditable = "false";
  el.dataset.k = p.k;
  if (p.k === "glyph") {
    el.className = "bw-chip bw-glyph";
    el.dataset.key = p.key;
    el.dataset.c = String(p.c || 0);
    el.textContent = BUTTON_TEXT[p.key] || p.key;
    el.style.background = rgb(BUTTON_RGB[p.key] || [255, 255, 50]);
    el.title = `the ${p.key.replace("-", " ")} button`;
  } else if (p.k === "name") {
    el.className = "bw-chip bw-name";
    el.dataset.c = String(p.c || 0);
    el.textContent = "Link";
    el.style.color = rgb(palette[p.c || 0] || palette[0]);
    el.title = "Link's name: the player's own";
  } else if (p.k === "box") {
    el.className = "bw-chip bw-next";
    el.textContent = "next box";
    el.title = "The player presses A for the next box";
  } else {
    const w = KEEP_WORDS.find(([re]) => re.test(p.mark)) || [null, "\u2022", "a mark of the game's"];
    el.className = "bw-chip bw-keep";
    el.dataset.mark = p.mark;
    el.textContent = w[1];
    el.title = w[2];
  }
  return el;
}

function draw(root, pieces, palette) {
  root.textContent = "";
  let run = "", runC = -1;
  const flush = () => {
    if (runC < 0) return;
    const el = document.createElement("span");
    el.dataset.c = String(runC);
    el.style.color = rgb(palette[runC] || palette[0]);
    el.textContent = run;
    root.appendChild(el);
    run = "";
    runC = -1;
  };
  for (const p of pieces) {
    if (p.k === "ch" || p.k === "nl") {
      const c = p.k === "nl" ? (runC >= 0 ? runC : 0) : p.c || 0;
      if (runC !== c) flush();
      runC = c;
      run += p.k === "nl" ? "\n" : p.ch;
    } else {
      flush();
      root.appendChild(chip(p, palette));
    }
  }
  flush();
  const tail = document.createElement("br");
  tail.dataset.tail = "1";
  root.appendChild(tail);
}

function colourOf(root, node) {
  for (let n = node.parentNode; n && n !== root; n = n.parentNode) {
    if (n.dataset && n.dataset.c !== undefined && !n.dataset.k) return +n.dataset.c;
  }
  return 0;
}

// The pieces the box holds now (as the maker left it: the browser's own spans and lines too)
export function readBox(root) {
  const out = [];
  const walk = (node) => {
    for (const ch of node.childNodes) {
      if (ch.nodeType === 3) {
        const c = colourOf(root, ch);
        for (const x of ch.data) {
          if (x === "\u200b") continue;
          out.push(x === "\n" ? { k: "nl" } : { k: "ch", ch: x === "\u00a0" ? " " : x, c });
        }
      } else if (ch.nodeType === 1) {
        const k = ch.dataset ? ch.dataset.k : undefined;
        if (k === "glyph") out.push({ k, key: ch.dataset.key, c: +(ch.dataset.c || 0) });
        else if (k === "name") out.push({ k, c: +(ch.dataset.c || 0) });
        else if (k === "box") out.push({ k });
        else if (k === "keep") out.push({ k, mark: ch.dataset.mark });
        else if (ch.tagName === "BR") out.push({ k: "nl", br: true });
        else {
          if ((ch.tagName === "DIV" || ch.tagName === "P") && out.length && out[out.length - 1].k !== "nl") {
            out.push({ k: "nl" });
          }
          walk(ch);
        }
      }
    }
  };
  walk(root);
  if (out.length && out[out.length - 1].br) out.pop();  // (the last line's own <br>: the caret's place)
  return out.map((p) => (p.br ? { k: "nl" } : p));
}

// Where a point of the DOM is, counted in pieces
function indexAt(root, node, offset) {
  let count = 0, done = false;
  const walk = (n) => {
    for (let i = 0; i < n.childNodes.length && !done; i++) {
      if (n === node && i === offset) {
        done = true;
        return;
      }
      const ch = n.childNodes[i];
      if (ch.nodeType === 3) {
        if (ch === node) {
          count += ch.data.slice(0, offset).replace(/\u200b/g, "").length;
          done = true;
          return;
        }
        count += ch.data.replace(/\u200b/g, "").length;
      } else if (ch.nodeType === 1) {
        if ((ch.dataset && ch.dataset.k) || ch.tagName === "BR") {
          count += 1;
          if (ch.contains(node)) {
            done = true;
            return;
          }
        } else walk(ch);
      }
    }
    if (n === node) done = true;
  };
  walk(root);
  return count;
}

function selectionIn(root) {
  const sel = typeof getSelection === "function" ? getSelection() : null;
  if (!sel || !sel.rangeCount) return null;
  const r = sel.getRangeAt(0);
  if (!root.contains(r.startContainer) || !root.contains(r.endContainer)) return null;
  const a = indexAt(root, r.startContainer, r.startOffset), b = indexAt(root, r.endContainer, r.endOffset);
  return [Math.min(a, b), Math.max(a, b)];
}

// The DOM's point at a piece's index, in the box as draw() made it
function pointAt(root, index) {
  let left = index;
  const kids = [...root.childNodes];
  for (let i = 0; i < kids.length; i++) {
    const ch = kids[i];
    if (ch.nodeType === 1 && ch.dataset && ch.dataset.tail) return [root, i];
    if (ch.nodeType === 1 && !ch.dataset.k && ch.tagName === "SPAN") {
      const t = ch.firstChild;
      const len = t ? t.data.length : 0;
      if (left <= len && t) return [t, left];
      left -= len;
    } else {
      if (left === 0) return [root, i];
      left -= 1;
    }
  }
  return [root, kids.length];
}

function placeCaret(root, a, b = a) {
  const sel = getSelection();
  const r = document.createRange();
  const [n1, o1] = pointAt(root, a), [n2, o2] = pointAt(root, b);
  r.setStart(n1, o1);
  r.setEnd(n2, o2);
  sel.removeAllRanges();
  sel.addRange(r);
}

// --------------------------------------------------------------------------------------------- the toolbar's work
const WORD = /[A-Za-z0-9'\u2019-]/;
const colourAt = (pieces, i) => {
  for (let j = i - 1; j >= 0; j--) {
    const p = pieces[j];
    if (p.k === "box") return 0;
    if (p.c !== undefined) return p.c;
  }
  return 0;
};

export const COLOUR_WORDS = ["Plain white", "Red", "Green", "Blue", "Yellow", "Light blue", "Pink", "Silver", "Orange"];
const PAD = [["A", "The A button"], ["B", "The B button"], ["C-left", "A C button (left)"],
  ["C-down", "A C button (down)"], ["C-right", "A C button (right)"], ["C-up", "A C button (up)"],
  ["Z", "The Z button"], ["R", "The R button"], ["stick", "The control stick"]];

// What the game would refuse, in plain words
function problemWords(p, lay) {
  if (p.code === "text-width") {
    const line = lay.lines[p.number];
    const w = line ? line.items.filter((it) => it.kind === "char").map((it) => it.ch).join("").trim() : "";
    return `"${w.length > 30 ? w.slice(0, 28) + "..." : w}" is too wide for the box: press Enter to break the line.`;
  }
  if (p.code === "text-lines") return "A box holds four lines: start a new box for the rest.";
  if (p.code === "text-letter") return "One of the letters isn't in the game's letters: keep to plain ones.";
  if (p.code === "text-choices") return "The answers need lines of their own at the end of the box.";
  if (p.code === "text-long") return "These words are too long for one message: share them over two lines of talk.";
  return "The game can't show part of this: change it in advanced mode.";
}

export function BoxWriter({ text, onChange, box = "plain", manifest, name = "message", full, scale = 1.6, onDone,
                            autoFocus = false, bare = false, label = "the words" }) {
  const ref = useRef(null);
  const sent = useRef(null);
  const drawnBox = useRef(null);
  const lastSel = useRef(null);
  const composing = useRef(false);
  const [, setTick] = useState(0);
  const palette = box === "sign" ? WOOD_TEXT_RGB : TEXT_RGB;
  const words = typeof text === "string" ? text : "";
  const lay = useMemo(() => layoutMessage(typeof full === "string" ? full : words, manifest, box, { name }),
    [full, words, manifest, box, name]);

  useLayoutEffect(() => {
    const root = ref.current;
    if (!root) return;
    if (sent.current === words && drawnBox.current === box && root.childNodes.length) return;
    const had = document.activeElement === root ? selectionIn(root) : null;
    draw(root, parseWords(words), palette);
    sent.current = words;
    drawnBox.current = box;
    if (had) placeCaret(root, Math.min(had[0], readBox(root).length), Math.min(had[1], readBox(root).length));
  }, [words, box]);
  useLayoutEffect(() => {
    if (autoFocus && ref.current) {
      ref.current.focus();
      const n = readBox(ref.current).length;
      placeCaret(ref.current, n);
    }
  }, []);

  const send = (t) => {
    if (t === sent.current) return;
    sent.current = t;
    onChange(t);
  };
  const typed = () => {
    if (composing.current || !ref.current) return;
    send(writeWords(readBox(ref.current)));
    setTick((n) => n + 1);
  };
  const remember = () => {
    const s = ref.current && selectionIn(ref.current);
    if (s) lastSel.current = s;
  };
  // A change made by the toolbar: the pieces and the selection after it
  const act = (fn) => {
    const root = ref.current;
    if (!root) return;
    const pieces = readBox(root);
    const s = selectionIn(root) || lastSel.current || [pieces.length, pieces.length];
    const r = fn(pieces, [Math.min(s[0], pieces.length), Math.min(s[1], pieces.length)]);
    if (!r) return;
    draw(root, r.pieces, palette);
    root.focus();
    placeCaret(root, r.caret[0], r.caret[1]);
    lastSel.current = r.caret;
    send(writeWords(r.pieces));
    sfx("place");
  };
  const paint = (c) => act((pieces, [a, b]) => {
    let s = a, e = b;
    if (s === e) {
      // nothing chosen: the word at the caret
      while (s > 0 && pieces[s - 1].k === "ch" && WORD.test(pieces[s - 1].ch)) s--;
      while (e < pieces.length && pieces[e].k === "ch" && WORD.test(pieces[e].ch)) e++;
      if (s === e) return null;
    }
    const out = pieces.map((p, i) => (i >= s && i < e && (p.k === "ch" || p.k === "glyph" || p.k === "name") ?
      { ...p, c } : p));
    return { pieces: out, caret: [s, e] };
  });
  const put = (piece) => act((pieces, [a, b]) => {
    const p = piece.k === "box" ? piece : { ...piece, c: colourAt(pieces, a) };
    return { pieces: [...pieces.slice(0, a), p, ...pieces.slice(b)], caret: [a + 1, a + 1] };
  });
  const keyDown = (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      document.execCommand("insertLineBreak");
    } else if (e.key === "Escape" && onDone) {
      e.preventDefault();
      onDone();
    }
  };
  const paste = (e) => {
    e.preventDefault();
    const t = (e.clipboardData && e.clipboardData.getData("text/plain")) || "";
    t.replace(/\r/g, "").split("\n").forEach((line, i) => {
      if (i) document.execCommand("insertLineBreak");
      if (line) document.execCommand("insertText", false, line);
    });
  };
  const hold = (e) => e.preventDefault();  // (a toolbar button keeps the box's caret)
  const limit = lay.lineMax ? (31 + lay.lineMax) * scale : null;
  const problems = lay.problems.filter((p, i, all) => all.findIndex((q) => q.code === p.code) === i);

  return html`<div class=${"bw" + (bare ? " bare" : "")} data-writer=${name}>
    <div class="bw-bar" role="toolbar" aria-label="colours and buttons">
      <span class="bw-group" title="Choose some words, then a colour">${COLORS.map((c, i) => html`<button
        type="button" key=${c} class="bw-swatch" data-colour=${c} title=${COLOUR_WORDS[i] + " words"}
        aria-label=${COLOUR_WORDS[i]} style=${{ background: rgb(palette[i]) }} onMouseDown=${hold}
        onClick=${() => paint(i)}></button>`)}</span>
      <span class="bw-group">${PAD.map(([k, tip]) => html`<button type="button" key=${k} class="bw-pad" data-pad=${k}
        title=${tip} aria-label=${tip} onMouseDown=${hold} onClick=${() => put({ k: "glyph", key: k })}
        style=${{ background: rgb(BUTTON_RGB[k] || [255, 255, 50]) }}>${BUTTON_TEXT[k] || k}</button>`)}</span>
      <span class="bw-group">
        <button type="button" class="bw-tool" data-tool="name" title="Link's name: the player's own"
          onMouseDown=${hold} onClick=${() => put({ k: "name" })}><${Art} name="text:name" size=${22} />
          <span>Link's name</span></button>
        <button type="button" class="bw-tool" data-tool="newbox" title="A new box: the player presses A for it"
          onMouseDown=${hold} onClick=${() => put({ k: "box" })}><${Art} name="text:newbox" size=${22} />
          <span>New box</span></button>
        ${onDone ? html`<button type="button" class="bw-tool bw-done" data-tool="done" onClick=${onDone}>Done</button>` :
          null}
      </span>
    </div>
    <div class=${"bw-stage k-" + box} style=${{ "--s": scale }}>
      <div class="bw-edit" ref=${ref} contentEditable="true" role="textbox" aria-multiline="true" aria-label=${label}
        spellcheck=${false} data-box=${box} onInput=${typed} onKeyDown=${keyDown} onKeyUp=${remember}
        onMouseUp=${remember} onBlur=${remember} onPaste=${paste}
        onCompositionStart=${() => { composing.current = true; }}
        onCompositionEnd=${() => { composing.current = false; typed(); }}></div>
      ${limit ? html`<span class="bw-limit" style=${{ left: `${limit}px` }} title="About as wide as the box goes" />` :
        null}
    </div>
    ${problems.length ? html`<ul class="bw-problems">${problems.map((p) => html`<li key=${p.code} data-code=${p.code}>
      ${problemWords(p, lay)}</li>`)}</ul>` : null}
  </div>`;
}
