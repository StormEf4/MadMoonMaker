// The project's text: every message in a list (/text: its first line, its box, the things that use it, its problems),
// and a message's own view (/text/NAME): MessageEditor in the box makerkit shows it in, what comes after it, and the
// things that name it, each a link. Its rename is the view's head's (the shell's), which takes its uses along.
import { html, useMemo, useState } from "../lib/html.js";
import { get, join, last } from "../lib/pointer.js";
import { manifest } from "../manifest.js";
import { navigate } from "../nav.js";
import { store, useProject } from "../store.js";
import { useProblems } from "../checks.js";
import { uses, usesOf } from "../refs.js";
import { Select, fresh } from "../forms/index.js";
import { Badge, Button } from "../ui/index.js";
import { MessageEditor } from "../text/editor.js";
import { layoutMessage, messageBox, titleNames } from "../text/layout.js";
import { Section, UseList, goUse, plural, whereOf, FormFallback } from "./common.js";

export const BOX_WORDS = { plain: "A plain box", tatl: "Tatl's box", sign: "A sign", top: "At the top",
                           bottom: "At the bottom", title: "A title card" };

const obj = (v) => (v && typeof v === "object" && !Array.isArray(v) ? v : {});
export const textOf = (m) => (typeof m === "string" ? m : m && typeof m.text === "string" ? m.text : "");
// A message's first line, its marks left out
const firstLine = (s) => s.split(/\n|\{break/)[0].replace(/\{[^}]*\}/g, "").trim();

function MessageRow({ name, msg, project, titles }) {
  const ptr = join("/text", name);
  const checked = useProblems(ptr);
  const words = textOf(msg);
  const box = messageBox(project, name, titles);
  const lay = useMemo(() => layoutMessage(words, manifest, box, { name }), [words, box, name]);
  const used = usesOf("message", name, project);
  const problems = [...checked, ...lay.problems.filter((p) => !checked.some((c) => c.message === p.message))
    .map((p) => ({ level: "error", message: p.message }))];
  const first = firstLine(words);
  return html`<tr data-message=${name} data-ptr=${ptr} class=${problems.some((p) => p.level === "error") ? "bad" :
    ""}>
    <td class="tx-name"><button type="button" class="linkish-plain" onClick=${() => navigate(ptr)}>${name}</button></td>
    <td class="tx-first">${first ? first : html`<em>(nothing written)</em>`}${lay.boxes.length > 1 ? html`<span
      class="tx-more">${plural(lay.boxes.length, "box", "boxes")}</span>` : null}</td>
    <td class="tx-box">${BOX_WORDS[box] || box}</td>
    <td class="tx-uses">${used.length ? html`<button type="button" class="linkish-plain" title=${whereOf(used[0].ptr,
      project)} onClick=${() => goUse(used[0].ptr)}>${whereOf(used[0].ptr, project)}</button>${used.length > 1 ?
      html` <button type="button" class="tx-and" onClick=${() => navigate(ptr)}>and ${used.length - 1} more</button>` :
      null}` : html`<em>not used yet</em>`}</td>
    <td class="tx-problems">${problems.length ? html`<${Badge} problems=${problems} /><span class="tx-problem">
      ${problems[0].message}</span>` : null}</td>
  </tr>`;
}

export function TextList() {
  const text = useProject((p) => obj(p && p.text));
  const project = useProject();
  const [q, setQ] = useState("");
  const titles = useMemo(() => titleNames(project), [project]);
  const names = Object.keys(text).filter((n) => !q || n.toLowerCase().includes(q.toLowerCase()) ||
    textOf(text[n]).toLowerCase().includes(q.toLowerCase()));
  const add = () => {
    const name = fresh(Object.keys(text), "message");
    store.batch("add message " + name, () => {
      if (!project.text || typeof project.text !== "object") store.set("/text", {});
      store.insert(join("/text", name), "");
    });
    navigate(join("/text", name));
  };
  const unused = Object.keys(text).filter((n) => !uses(project).message.has(n)).length;
  return html`<div class="bk text-list">
    <div class="tx-head">
      <input class="in tx-find" type="search" placeholder="Find a message by its name or its words" aria-label="find"
        value=${q} onInput=${(e) => setQ(e.currentTarget.value)} />
      <span class="tx-count">${plural(Object.keys(text).length, "message")}${unused ? `, ${unused} not used yet` : ""}
      </span>
      <${Button} small icon="plus" onClick=${add}>Add a message<//>
    </div>
    ${names.length ? html`<table class="tx-table"><thead><tr><th>Name</th><th>Its first line</th><th>Its box</th>
      <th>Used by</th><th>Problems</th></tr></thead><tbody>${names.map((n) => html`<${MessageRow} key=${n} name=${n}
      msg=${text[n]} project=${project} titles=${titles} />`)}</tbody></table>` :
      html`<p class="uses-none">${q ? "No message has that in its name or words." :
        "No messages yet: Add a message, or write one from what shows it (a talk, a sign, a title)."}</p>`}
  </div>`;
}

export function MessageView({ ptr }) {
  const name = last(ptr);
  const msg = useProject((p) => get(p, ptr));
  const project = useProject();
  const checked = useProblems(ptr);
  const titles = useMemo(() => titleNames(project), [project]);
  const box = messageBox(project, name, titles);
  const isTitle = titles.has(name);
  const words = textOf(msg);
  const isObj = msg && typeof msg === "object";
  const names = Object.keys(obj(project.text)).filter((n) => n !== name);
  const write = (t) => store.set(isObj ? join(ptr, "text") : ptr, t, "write " + name);
  const setBox = (b) => {
    if (isObj) store.set(join(ptr, "box"), b, "change its box");
    else store.set(ptr, b === "plain" ? words : { text: words, box: b }, "change its box");
  };
  const setNext = (n) => {
    const base = isObj ? { ...msg } : { text: words };
    if (n) base.next = n;
    else delete base.next;
    store.set(ptr, Object.keys(base).length === 1 ? base.text : base, "change what comes after it");
  };
  const others = checked.filter((d) => !/^text-/.test(d.code || ""));
  return html`<div class="bk message-view">
    ${isTitle ? html`<p class="bk-note">A title card: ${whereOf((usesOf("message", name, project).find((u) =>
      u.key === "title") || { ptr: "" }).ptr, project)} shows it as its title, so its box is the title card's.</p>` :
      null}
    <${MessageEditor} key=${name} name=${name} text=${words} box=${box} manifest=${manifest} onChange=${write}
      onBoxChange=${isTitle ? undefined : setBox} />
    ${others.length ? html`<div class="bk-problems">${others.map((d) => html`<p class=${d.level}>${d.message}</p>`)}
      </div>` : null}
    <${Section} title="After it" note="Another message shown when this one closes">
      <div class="pick" data-ptr=${join(ptr, "next")}><${Select} label="the message after it" options=${["", ...names]}
        labels=${["Nothing: the talk goes on", ...names]} value=${isObj && msg.next ? msg.next : ""}
        onChange=${setNext} />${isObj && msg.next ? html`<${Button} small icon="link" title="Go to it"
        onClick=${() => navigate(join("/text", msg.next))}>${msg.next}<//>` : null}</div><//>
    <${Section} title="Named by"><${UseList} list=${usesOf("message", name, project)}
      empty="Nothing names it yet: a talk's line, a sign, a title or a shop can." /><//>
    <${FormFallback} ptr=${ptr} />
  </div>`;
}
