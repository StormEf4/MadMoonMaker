// A project's message laid out as makerkit's check reads it (makerkit/text.py, encode): its boxes, their lines, each
// line's width in the game's pixels, and every problem, the first in makerkit's own words and at the same place, so
// the editor never disagrees with the build. Pure: the runtime's manifest (its font_widths and box_line_max) is all it
// reads. Tested against makerkit's own answers (text.measure) in dev/test-text.js.
//
// layoutMessage(text, manifest, box, {name}) answers:
//   {box, type, lineMax, linesMax, boxes: [{index, lines, choice, start, end}], lines (every line, boxes one after
//    another), widest, size (its bytes), problems: [{code, message, box, line, number, start, end}], error (the
//    first problem, the one makerkit gives: null when it has none)}
// Each line: {box, index (in its box), number (in the message), start, end (its place in the text), width, over (the
// pen went past its box's most), overAt (where it did), past (a line past its box's four), items}. Each item, drawn
// left to right: {kind: "char" | "glyph" | "name" | "shift" | "mark" | "bad", x, w, color, start, end, ...}.

export const BOXES = { plain: 0x0000, tatl: 0x0200, sign: 0x0120, top: 0x0010, bottom: 0x0020, title: 0x0c00 };
export const BOX_NAMES = Object.keys(BOXES);
export const boxType = (box) => (BOXES[box] >> 8) & 0xf;

// The marks, as makerkit's CTRL, CTRL_ARG2 and CTRL_ARG1 (Maps: a mark's name is never looked up on a prototype)
export const COLORS = ["white", "red", "green", "blue", "yellow", "lightblue", "pink", "silver", "orange"];
export const BUTTONS = ["A", "B", "C", "L", "R", "Z", "C-up", "C-down", "C-left", "C-right", "target", "stick"];
const CTRL = new Map([
  ["/", 0x00], ...COLORS.map((c, i) => [c, i]),
  ["break", 0x10], ["name", 0x16], ["quick", 0x17], ["/quick", 0x18], ["persistent", 0x1a],
  ...BUTTONS.map((b, i) => [b, 0xb0 + i]),
  ["two-choice", 0xc2], ["three-choice", 0xc3],
]);
const CTRL_ARG2 = new Map([["fade", 0x1c], ["fade-skippable", 0x1d], ["sfx", 0x1e], ["delay", 0x1f],
  ["break-delayed", 0x1b]]);
const CTRL_ARG1 = new Map([["shift", 0x14]]);
export const MARKS = [...CTRL.keys(), ...CTRL_ARG2.keys(), ...CTRL_ARG1.keys()];

export const GLYPH_PX = 12; // a button's glyph
export const NAME_PX = 8 * 8; // Link's name: up to 8 letters, measured at its widest
export const LINES_MAX = 4;
export const SCALE = 0.75; // textCharScale in a text box
export const SPACE_PX = 6;
export const BYTES_MAX = 1280;
const HEADER = 11; // the message's header: its box, no item, its next, no prices
const TOKEN = /\{([^{}]*)\}/g;

// A letter's width as the game's pen moves: (s32)(sNESFontWidths[c - ' '] * textCharScale), a space 6
export function charWidth(code, widths) {
  return code === 0x20 ? SPACE_PX : Math.trunc((widths[code - 0x20] || 0) * SCALE);
}

// The box's most: the widest line the game itself has in that box type (the manifest's box_line_max), or null
export function lineMax(manifest, box) {
  const v = ((manifest && manifest.box_line_max) || {})[String(boxType(box))];
  return v === undefined ? null : v;
}

// Python's repr() of a string, as makerkit's messages quote names and letters
const NOT_PRINTABLE = /[\p{Cc}\p{Cf}\p{Cs}\p{Co}\p{Cn}\p{Zl}\p{Zp}\p{Zs}]/u;
export function pyRepr(v) {
  if (v === null || v === undefined) return "None";
  if (typeof v === "boolean") return v ? "True" : "False";
  if (typeof v !== "string") return String(v);
  const q = v.includes("'") && !v.includes('"') ? '"' : "'";
  let out = q;
  for (const ch of v) {
    const c = ch.codePointAt(0);
    if (ch === "\\") out += "\\\\";
    else if (ch === q) out += "\\" + q;
    else if (ch === "\n") out += "\\n";
    else if (ch === "\r") out += "\\r";
    else if (ch === "\t") out += "\\t";
    else if (c < 0x20 || c === 0x7f || (c > 0x7f && ch !== " " && NOT_PRINTABLE.test(ch))) {
      out += c <= 0xff ? "\\x" + c.toString(16).padStart(2, "0")
        : c <= 0xffff ? "\\u" + c.toString(16).padStart(4, "0") : "\\U" + c.toString(16).padStart(8, "0");
    } else out += ch;
  }
  return out + q;
}

const isNumber = (arg) => /^[0-9]+$/.test(arg);

// The messages a project shows as title cards: each one a scene or a boss names as its "title" (project.py, and the
// boss part's parts/boss.py, give it the "title" box when it names none)
export function titleNames(project) {
  const text = (project && project.text) || {};
  const names = new Set();
  const walk = (v) => {
    if (Array.isArray(v)) v.forEach(walk);
    else if (v && typeof v === "object") {
      for (const [k, x] of Object.entries(v)) {
        if (k === "title" && typeof x === "string" && Object.hasOwn(text, x)) names.add(x);
        else if (k !== "text") walk(x);
      }
    }
  };
  walk(project);
  return names;
}

// The box a project's message is shown in, as makerkit writes it: its own, a title card's for a title, or the plain box
export function messageBox(project, name, titles = titleNames(project)) {
  const m = ((project && project.text) || {})[name];
  if (m && typeof m === "object" && m.box !== undefined) return m.box;
  return titles.has(name) ? "title" : "plain";
}

// makerkit's _line_of: the line a too-wide letter is on, as its message quotes it (from the last new line before the
// next mark, the marks left out)
function lineOf(text, end) {
  const start = end > 0 ? text.lastIndexOf("\n", end - 1) + 1 : 0;
  return text.slice(start, end).replace(TOKEN, "");
}

export function layoutMessage(text, manifest, box = "plain", opts = {}) {
  const name = opts.name === undefined ? "message" : opts.name;
  const nm = pyRepr(name);
  const widths = (manifest && manifest.font_widths) || []; // (no manifest yet: every letter 0 wide, no most)
  const known = typeof box === "string" && Object.hasOwn(BOXES, box);
  const shape = known ? box : "plain";
  const max = lineMax(manifest, shape);
  const out = {
    box, type: boxType(shape), lineMax: max, linesMax: LINES_MAX, boxes: [], lines: [], widest: 0, size: HEADER,
    problems: [], error: null,
  };
  const problem = (code, message, at, start, end) => {
    out.problems.push({ code, message, box: at.box, line: at.index, number: at.number, start, end });
  };
  text = typeof text === "string" ? text : "";
  if (!known) {
    problem("box", `message ${nm}: box ${pyRepr(box)} is none of ${BOX_NAMES.join(", ")}`,
      { box: 0, index: 0, number: 0 }, 0, text.length);
  }

  let color = 0;
  let choice = 0; // the last choice mark's lines (makerkit's choice_lines: the message's, not a box's)
  let px = 0;
  let cur = null; // the box being written
  let line = null; // the line being written
  const newBox = (start) => {
    cur = { index: out.boxes.length, lines: [], choice: 0, start, end: text.length };
    out.boxes.push(cur);
    color = 0; // the game draws each box from its default colour
  };
  const newLine = (start) => {
    px = 0;
    line = {
      box: cur.index, index: cur.lines.length, number: out.lines.length, start, end: text.length, width: 0,
      over: false, overAt: null, past: cur.lines.length >= LINES_MAX, items: [],
    };
    cur.lines.push(line);
    out.lines.push(line);
  };
  const endLine = (end) => {
    line.end = end;
    line.width = px;
    if (line.problem) line.problem.end = end; // a line too wide: from where it went past to its end
  };
  const pen = (n, item, end) => {
    // The pen moved along the line: past its box's most, the first time, is a problem (makerkit's text-width)
    item.x = px;
    item.w = n;
    line.items.push(item);
    px += n;
    out.widest = Math.max(out.widest, px);
    if (max && px > max && !line.over) {
      line.over = true;
      line.overAt = item.start;
      problem("text-width", `message ${nm}: the line "${lineOf(text, end)}" is wider than the game's widest in a ` +
        `${box} box (${max} pixels): break it with \\n`, line, item.start, text.length);
      line.problem = out.problems[out.problems.length - 1];
    }
  };
  newBox(0);
  newLine(0);

  let pos = 0;
  const tokens = [...text.matchAll(TOKEN)];
  for (let t = 0; t <= tokens.length; t++) {
    const m = tokens[t];
    const chunkEnd = m ? m.index : text.length;
    for (let i = pos; i < chunkEnd;) {
      const c = text.codePointAt(i);
      const ch = String.fromCodePoint(c);
      const next = i + ch.length;
      if (ch === "\n") {
        out.size += 1;
        endLine(i);
        newLine(next);
        if (line.index === LINES_MAX) { // the first line past four in its box
          problem("text-lines", `message ${nm}: more than ${LINES_MAX} lines in a box (start a new one with {break})`,
            line, i, next);
        }
        i = next;
        continue;
      }
      if (c < 0x20 || c >= 0x7f) {
        problem("text-letter", `message ${nm}: ${pyRepr(ch)} isn't a letter the game's font has (keep to plain ASCII)`,
          line, i, next);
        line.items.push({ kind: "bad", text: ch, x: px, w: 0, color, start: i, end: next });
        i = next;
        continue;
      }
      out.size += 1;
      pen(charWidth(c, widths), { kind: "char", ch, color, start: i, end: next }, chunkEnd);
      i = next;
    }
    if (!m) break;
    pos = m.index + m[0].length;
    const tok = m[1];
    const colon = tok.indexOf(":");
    const key = colon < 0 ? tok : tok.slice(0, colon);
    const arg = colon < 0 ? "" : tok.slice(colon + 1);
    const at = { start: m.index, end: pos };
    if (CTRL.has(key) && !arg) {
      const code = CTRL.get(key);
      out.size += 1;
      if (key === "break") {
        line.items.push({ kind: "mark", key, x: px, w: 0, color, ...at }); // (the box's end, drawn as its own mark)
        endLine(m.index);
        cur.end = m.index;
        newBox(pos);
        newLine(pos);
      } else if (key === "two-choice" || key === "three-choice") {
        choice = key === "two-choice" ? 2 : 3;
        cur.choice = choice;
        line.items.push({ kind: "mark", key, x: px, w: 0, color, ...at });
      } else if (code >= 0xb0 && code <= 0xbb) {
        pen(GLYPH_PX, { kind: "glyph", key, color, ...at }, m.index);
      } else if (key === "name") {
        pen(NAME_PX, { kind: "name", color, ...at }, m.index);
      } else if (code <= 0x08) {
        color = code;
        line.items.push({ kind: "mark", key: "color", color, x: px, w: 0, ...at });
      } else {
        line.items.push({ kind: "mark", key, x: px, w: 0, color, ...at });
      }
    } else if (CTRL_ARG2.has(key)) {
      if (!(isNumber(arg) && Number(arg) <= 0xffff)) {
        problem("text-mark", `message ${nm}: {${tok}} needs a number`, line, at.start, at.end);
        line.items.push({ kind: "bad", text: m[0], x: px, w: 0, color, ...at });
        continue;
      }
      out.size += 3;
      if (key === "break-delayed") { // the game's box break after a wait: a new box, as {break}
        line.items.push({ kind: "mark", key, arg: Number(arg), x: px, w: 0, color, ...at });
        endLine(m.index);
        cur.end = m.index;
        newBox(pos);
        newLine(pos);
      } else {
        line.items.push({ kind: "mark", key, arg: Number(arg), x: px, w: 0, color, ...at });
      }
    } else if (CTRL_ARG1.has(key)) {
      if (!(isNumber(arg) && Number(arg) <= 0xff)) {
        problem("text-mark", `message ${nm}: {${tok}} needs a number up to 255`, line, at.start, at.end);
        line.items.push({ kind: "bad", text: m[0], x: px, w: 0, color, ...at });
        continue;
      }
      out.size += 2;
      pen(Number(arg), { kind: "shift", arg: Number(arg), color, ...at }, m.index);
    } else {
      problem("text-mark", `message ${nm}: {${tok}} isn't a mark makerkit knows`, line, at.start, at.end);
      line.items.push({ kind: "bad", text: m[0], x: px, w: 0, color, ...at });
    }
  }
  endLine(text.length);
  out.size += 1; // its end
  if (choice && cur.lines.length < choice) {
    const mark = [...tokens].reverse().find((m) => m[1] === "two-choice" || m[1] === "three-choice");
    problem("text-choices", `message ${nm}: a ${choice}-choice box needs its choices on its last ${choice} lines`,
      line, mark ? mark.index : 0, mark ? mark.index + mark[0].length : text.length);
  }
  if (out.size > BYTES_MAX) {
    problem("text-long", `message ${nm} is ${out.size} bytes, past the game's ${BYTES_MAX}`, line, 0, text.length);
  }
  out.error = out.problems[0] || null;
  return out;
}
