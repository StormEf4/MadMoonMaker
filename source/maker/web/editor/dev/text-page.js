// The text part's dev page (text.html): the samples' messages in MessageEditor, a free one to type, every preview
// at once (?gallery), and the layout checked against makerkit's own answers (?cases=FILE, written by
// maker/tests/text_cases.py): window.__textResults. ?message=SAMPLE/NAME opens one; window.__changes keeps what
// the editor's onChange gave.
import { html, render, useState } from "../src/lib/html.js";
import { MessageEditor } from "../src/text/editor.js";
import { MessagePreview } from "../src/text/preview.js";
import { layoutMessage, messageBox, titleNames } from "../src/text/layout.js";

const q = new URLSearchParams(location.search);
const get = async (url) => (await fetch(url)).json();
const manifest = await get(q.get("manifest") || "../../runtime.json");
const samples = await get(q.get("samples") || "../../samples.json");
const messages = [];
for (const s of samples) {
  const p = await get(`../../samples/${s.file}`);
  // a scene's or a boss's title is in the "title" box when it names none, as makerkit writes it
  const titles = titleNames(p);
  for (const [name, m] of Object.entries(p.text || {})) {
    const msg = typeof m === "string" ? { text: m } : m;
    messages.push({ id: `${s.file.replace(/\.json$/, "")}/${name}`, name, text: msg.text || "",
      box: messageBox(p, name, titles) });
  }
}
messages.push({ id: "scratch/message", name: "message", text: "Type here.", box: "plain" });
// Made up: one in every box, every kind of mark among them
for (const [name, box, text] of [
  ["tatl", "tatl", "{name}! Listen: hold {Z} to look at it,\nthen press {A} to talk.{break}" +
    "{lightblue}Tatl{/} knows the way."],
  ["top", "top", "{quick}All at once!{/quick} Then a pause{delay:30}...\nand a sound.{sfx:18432}{persistent}"],
  ["bottom", "bottom", "Shift{shift:20}ed along.\n{C-left}{C-down}{C-right}{C-up} {stick} {target} {L} {R} {B} {C}"],
  ["choices", "plain", "Well?{break-delayed:40}{silver}Pick one.{/}\n{three-choice}{green}Yes\nNo\nMaybe{/}"],
  ["sign", "sign", "{orange}North{/}: the Clock Tower\n{pink}South{/}: the {red}keep{/}{fade:90}"],
  ["title", "title", "The Long Hall"],
  ["too-many", "plain", "One\nTwo\nThree\nFour\nFive, one too many, and much too wide for its box."],
]) messages.push({ id: `made-up/${name}`, name, text, box });

// The layout against makerkit's answers: each case's first problem (its code, its words), each line's box and width
// as far as makerkit read, and, when it has none, every line, the widest, the bytes and the box's most
function check(cases) {
  const failures = [];
  const where = ["text-width", "text-lines", "text-letter", "text-mark"];
  let boxes = 0;
  for (const c of cases) {
    const a = c.answer;
    const lay = layoutMessage(c.text, manifest, c.box === null ? undefined : c.box, { name: c.name });
    const err = lay.error;
    const why = [];
    const verdict = (takes) => (takes ? "takes it" : "refuses it");
    if (a.ok !== !err) why.push(`makerkit ${verdict(a.ok)}, the layout ${verdict(!err)}`);
    if (!a.ok && err) {
      if (err.code !== a.code) why.push(`code: makerkit ${a.code}, layout ${err.code}`);
      if (err.message !== a.error) {
        why.push(`words: makerkit ${JSON.stringify(a.error)}, layout ${JSON.stringify(err.message)}`);
      }
      if (where.includes(a.code) && err.number !== a.lines.length) {
        why.push(`where: makerkit's line ${a.lines.length}, the layout's ${err.number}`);
      }
    }
    for (let i = 0; i < a.lines.length; i++) {
      const l = lay.lines[i];
      if (!l || l.box !== a.lines[i][0] || l.width !== a.lines[i][1]) {
        why.push(`line ${i}: makerkit [${a.lines[i]}], layout ${l ? `[${l.box},${l.width}]` : "none"}`);
        break;
      }
    }
    if (a.ok) {
      if (lay.lines.length !== a.lines.length) {
        why.push(`lines: makerkit ${a.lines.length}, layout ${lay.lines.length}`);
      }
      if (lay.widest !== a.widest) why.push(`widest: makerkit ${a.widest}, layout ${lay.widest}`);
      if (lay.size !== a.size) why.push(`bytes: makerkit ${a.size}, layout ${lay.size}`);
      if (lay.lineMax !== a.line_max) why.push(`most: makerkit ${a.line_max}, layout ${lay.lineMax}`);
    }
    // a message of the project's text (not a part's own: an item's name, its "about" given as text) in its box
    const mine = c.sample && messages.find((m) => m.id === `${c.sample}/${c.name}`);
    if (mine) boxes++;
    if (mine && mine.box !== c.box) why.push(`box: makerkit's ${c.box}, the editor's ${mine.box}`);
    if (why.length) failures.push({ id: c.id, text: c.text, box: c.box, why });
  }
  const count = (f) => cases.filter(f).length;
  return { total: cases.length, passed: cases.length - failures.length, failures,
    samples: count((c) => c.sample), boxes, refused: count((c) => !c.answer.ok) };
}

let results = null;
if (q.get("cases")) {
  const doc = await get(q.get("cases"));
  results = check(doc.cases);
  results.runtime = doc.runtime === manifest.id;
  window.__textResults = results;
}

window.__changes = [];
function App() {
  const [all, setAll] = useState(messages);
  const [at, setAt] = useState(Math.max(0, messages.findIndex((m) => m.id === q.get("message"))));
  const m = all[at];
  const change = (patch) => {
    window.__changes.push(patch);
    setAll(all.map((x, i) => (i === at ? { ...x, ...patch } : x)));
  };
  const groups = [...new Set(all.map((x) => x.id.split("/")[0]))];
  return html`<div class="page">
    <nav>${groups.map((g) => html`<h2>${g}</h2>${all.map((x, i) => (x.id.split("/")[0] !== g ? null : html`<button
        aria-current=${i === at} data-message=${x.id} onClick=${() => setAt(i)}>${x.name}${layoutMessage(x.text,
        manifest, x.box).error ? html` <span class="bad">\u25cf</span>` : null}</button>`))}`)}</nav>
    <main>
      ${results ? html`<div class=${"results" + (results.failures.length ? " fail" : "")} data-results>
        The layout agrees with makerkit on ${results.passed} of ${results.total} messages (${results.samples} from the
        samples; makerkit refuses ${results.refused})${results.runtime ? "" : ": the cases are another runtime's!"}.
        ${results.failures.length ? html`<pre>${results.failures.slice(0, 30)
          .map((f) => `${f.id} ${JSON.stringify(f.text)}\n  ${f.why.join("\n  ")}`).join("\n")}</pre>` : null}
        </div>` : null}
      ${q.has("gallery") ? html`<div class="gallery">${all.map((x) => html`<figure>
          <figcaption>${x.id} (${x.box})</figcaption>
          <${MessagePreview} text=${x.text} box=${x.box} manifest=${manifest} name=${x.name} scale=${1.5} />
        </figure>`)}</div>`
        : html`<h1>${m.id}</h1>
        <${MessageEditor} name=${m.name} text=${m.text} box=${m.box} manifest=${manifest}
          onChange=${(text) => change({ text })} onBoxChange=${(box) => change({ box })} />`}
    </main>
  </div>`;
}
const app = document.getElementById("app");
app.textContent = "";
render(html`<${App} />`, app);
