// The project's flags (/flags): each kept through the Song of Time or for the cycle, with where it's set and where
// it's read (found by walking the project: refs.js), each a link; added, renamed (every use following, one step of
// the undo) and deleted (refused while anything uses it).
import { html, useState } from "../lib/html.js";
import { join } from "../lib/pointer.js";
import { manifest } from "../manifest.js";
import { store, useProject } from "../store.js";
import { useProblems } from "../checks.js";
import { renameRef, taken, uses } from "../refs.js";
import { fresh } from "../forms/index.js";
import { ProblemList } from "../forms/inputs.js";
import { Button } from "../ui/index.js";
import { Choice, UseList, plural } from "./common.js";

const arr = (v) => (Array.isArray(v) ? v : []);
const nameOf = (f) => (typeof f === "string" ? f : f && typeof f.name === "string" ? f.name : "");
const SETS = new Set(["sets", "clears"]);
// (a once pickup and a heart container are read too: each is there only while its flag isn't set)
const READS = (u) => u.role === "reads" || u.key === "once" || u.key === "heart";

function FlagRow({ i, f, list }) {
  const ptr = join("/flags", i);
  const name = nameOf(f);
  const cycle = !!(f && typeof f === "object" && f.cycle);
  const [draft, setDraft] = useState(null);
  const [why, setWhy] = useState("");
  const problems = useProblems(ptr);
  const done = () => {
    const n = draft === null ? null : draft.trim();
    setDraft(null);
    if (n === null || n === name) return setWhy("");
    if (!n) return setWhy("A flag needs a name.");
    if (taken("flag", n)) return setWhy(`Another flag is called ${n}.`);
    renameRef("flag", name, n, "rename flag " + name);
    return setWhy("");
  };
  const setLife = (life) => store.set(ptr, life === "cycle" ? { name, cycle: true } : name,
                                      life === "cycle" ? "make it a flag for the cycle" : "keep it");
  const sets = list.filter((u) => SETS.has(u.role));
  const reads = list.filter(READS);
  return html`<section class="flag" data-ptr=${ptr} data-flag=${name}>
    <header class="flag-head">
      <input class=${"in mono flag-name" + (why ? " bad" : "")} aria-label="its name" spellcheck="false"
        value=${draft === null ? name : draft} onInput=${(e) => setDraft(e.currentTarget.value)} onBlur=${done}
        onKeyDown=${(e) => (e.key === "Enter" ? e.currentTarget.blur() : e.key === "Escape" && setDraft(null))} />
      <${Choice} label="how long it lasts" value=${cycle ? "cycle" : "kept"} onChange=${setLife} options=${[
        { id: "kept", label: "Kept", help: "Kept through the Song of Time: set for good" },
        { id: "cycle", label: "For the cycle", help: "Cleared when Link plays the Song of Time" }]} />
      <span class="flag-uses">${list.length ? plural(list.length, "use") : "not used yet"}</span>
      <${Button} small icon="trash" class="flag-del" disabled=${list.length > 0}
        title=${list.length ? `It's still used (${plural(list.length, "use")}, below): change them first` :
          "Delete it"} onClick=${() => store.remove(ptr, "delete flag " + name)}>Delete<//>
    </header>
    ${why ? html`<p class="flag-why">${why}</p>` : null}
    <${ProblemList} list=${problems} />
    <div class="flag-cols">
      <div><h4>Set by</h4><${UseList} list=${sets} roles empty="Nothing sets it yet." /></div>
      <div><h4>Read by</h4><${UseList} list=${reads} empty="Nothing reads it yet." /></div>
    </div>
  </section>`;
}

export function FlagsView() {
  const flags = useProject((p) => arr(p && p.flags));
  const project = useProject();
  const all = uses(project).flag;
  const names = flags.map(nameOf);
  const values = (manifest && manifest.values) || {};
  const kept = flags.filter((f) => !(f && typeof f === "object" && f.cycle)).length;
  const missing = [...all.keys()].filter((n) => !names.includes(n));
  const add = (name = fresh(names, "flag")) => store.batch("add flag " + name, () => {
    if (!Array.isArray(store.get("/flags"))) store.set("/flags", []);
    store.insert("/flags/-", name);
  });
  return html`<div class="bk flags-view">
    <p class="bk-lead">Flags remember what Link has done. A kept flag lasts through the Song of Time; a flag for the
      cycle is cleared when he plays it, and the three days start again.</p>
    <div class="flags-head">
      <span>${plural(kept, "kept flag")} of ${values.MOD_MAKER_FLAGS_KEEP || "?"}, ${plural(flags.length - kept,
        "flag")} for the cycle of ${values.MOD_MAKER_FLAGS_CYCLE || "?"}</span>
      <${Button} small icon="plus" onClick=${() => add()} id="add-flag">Add a flag<//>
    </div>
    ${flags.map((f, i) => html`<${FlagRow} key=${i + ":" + nameOf(f)} i=${i} f=${f} list=${all.get(nameOf(f)) || []}
      />`)}
    ${flags.length ? null : html`<p class="uses-none">No flags yet. Add one, or make one from what sets it.</p>`}
    ${missing.length ? html`<section class="flag missing"><h4>Named, but not one of the project's flags</h4>
      ${missing.map((n) => html`<div class="flag-missing" key=${n}><span class="mono">${n}</span>
        <${Button} small icon="plus" onClick=${() => add(n)}>Make it a flag<//>
        <${UseList} list=${all.get(n)} roles /></div>`)}</section>` : null}
  </div>`;
}
