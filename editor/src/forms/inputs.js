// The forms' plain inputs: a field's row (its label, its control, its help and its problems), numbers, words,
// choices, yes or no. Each takes its value and answers onChange(value): the fields write it through the store.
import { html, useState, createContext } from "../lib/html.js";
import { same } from "../lib/pointer.js";
import { Badge, Button, Icon } from "../ui/index.js";

// What a form needs from the screen it's on: which pointers are things of their own (shown as a link, not inline),
// how to go to one, and how to show a thing in the inspector
export const FormContext = createContext({ nodeAt: () => null, go: () => {}, inspect: null, adder: () => null });

export const words = (key) => String(key).replace(/_/g, " ");

export function ProblemList({ list }) {
  if (!list || !list.length) return null;
  return html`<ul class="f-problems">${list.map((d, i) => html`<li key=${i} class=${d.level}>
    <${Icon} name=${d.level === "error" ? "error" : "warn"} size=${13} /><span>${d.message}</span></li>`)}</ul>`;
}

// A field's row: label, control, help; data-ptr is where a problem's click lands
export function Row({ ptr, label, help, problems, children, actions, missing, cls = "" }) {
  return html`<div class=${`f-row${missing ? " missing" : ""}${problems && problems.length ? " has-" +
    (problems.some((d) => d.level === "error") ? "error" : "warning") : ""} ${cls}`} data-ptr=${ptr}>
    <label class="f-label" title=${help || ""}>${label}</label>
    <div class="f-control">${children}${help ? html`<div class="f-help" title=${help}>${help}</div>` : null}
      <${ProblemList} list=${problems} /></div>
    ${actions ? html`<div class="f-actions">${actions}</div>` : null}
  </div>`;
}

export function RowActions({ item, onRemove, removeTitle = "Remove", onInspect }) {
  return html`${onInspect ? html`<${Button} small icon="inspect" title="Show it in the inspector, beside this"
      onClick=${onInspect} />` : null}${item ? html`<${Button} small icon="up" title="Move up" disabled=${item.index === 0}
      onClick=${item.up} /><${Button} small icon="down" title="Move down" disabled=${item.index === item.count - 1}
      onClick=${item.down} />` : null}${onRemove ? html`<${Button} small icon="x" title=${removeTitle}
      class="f-x" onClick=${onRemove} />` : null}`;
}

const numberOk = (s, n) => Number.isFinite(n) && (s.type !== "integer" || Number.isInteger(n)) &&
  (s.minimum === undefined || n >= s.minimum) && (s.maximum === undefined || n <= s.maximum);

export function rangeText(s) {
  const lo = s.minimum, hi = s.maximum;
  const whole = s.type === "integer" ? "a whole number" : "a number";
  if (lo !== undefined && hi !== undefined) return `${whole}, ${lo} to ${hi}`;
  if (lo !== undefined) return `${whole}, ${lo} or more`;
  if (hi !== undefined) return `${whole}, ${hi} or less`;
  return whole;
}

// A number: typed (a draft kept while it's being typed), or stepped with the arrow keys (shift: by ten)
export function NumberInput({ value, s = {}, onChange, label, placeholder, small }) {
  const [draft, setDraft] = useState(null);
  const shown = draft !== null && Number(draft) === value ? draft :
    value === undefined || value === null ? "" : String(value);
  const bad = (draft !== null && draft.trim() !== "" && !Number.isFinite(Number(draft))) ||
    (typeof value === "number" && !numberOk(s, value)) || (value !== undefined && typeof value !== "number");
  const put = (n) => {
    onChange(s.type === "integer" ? Math.round(n) : n);
  };
  return html`<input class=${"in num" + (bad ? " bad" : "") + (small ? " small" : "")} inputmode="decimal"
    aria-label=${label} value=${shown} placeholder=${placeholder ?? (s.default !== undefined ? String(s.default) : "")}
    title=${rangeText(s)}
    onInput=${(e) => {
      const t = e.currentTarget.value;
      setDraft(t);
      if (t.trim() !== "" && Number.isFinite(Number(t))) onChange(Number(t));
    }}
    onKeyDown=${(e) => {
      if (e.key !== "ArrowUp" && e.key !== "ArrowDown") return;
      e.preventDefault();
      const step = (e.shiftKey ? 10 : 1) * (e.key === "ArrowUp" ? 1 : -1);
      setDraft(null);
      put((typeof value === "number" ? value : 0) + step);
    }}
    onBlur=${() => setDraft(null)} />`;
}

export function TextInput({ value, onChange, multiline, label, placeholder, pattern, mono }) {
  const bad = typeof value === "string" && pattern && !new RegExp(pattern, "u").test(value);
  const cls = "in" + (bad ? " bad" : "") + (mono ? " mono" : "");
  const text = typeof value === "string" ? value : value === undefined ? "" : JSON.stringify(value);
  if (multiline) {
    const rows = Math.min(10, Math.max(2, text.split("\n").length + (text.length > 60 ? 1 : 0)));
    return html`<textarea class=${cls} rows=${rows} aria-label=${label} placeholder=${placeholder}
      value=${text} onInput=${(e) => onChange(e.currentTarget.value)} />`;
  }
  return html`<input class=${cls} aria-label=${label} value=${text} placeholder=${placeholder}
    title=${bad ? "doesn't match " + pattern : ""} onInput=${(e) => onChange(e.currentTarget.value)} />`;
}

// One of a few values (an enum's): a value not among them is shown as it is, never changed by being shown
export function Select({ options, value, onChange, labels, label, blank }) {
  const i = options.findIndex((o) => same(o, value));
  const other = i === -1;
  return html`<select class=${"in" + (other && value !== undefined ? " bad" : "")} aria-label=${label}
    value=${other ? "other" : String(i)}
    onChange=${(e) => e.currentTarget.value !== "other" && onChange(options[+e.currentTarget.value])}>
    ${other ? html`<option value="other">${value === undefined ? blank || "(not set)" :
      JSON.stringify(value) + " (not one of these)"}</option>` : null}
    ${options.map((o, k) => html`<option value=${String(k)}>${labels ? labels[k] :
      typeof o === "string" ? o : JSON.stringify(o)}</option>`)}
  </select>`;
}

export function Check({ value, onChange, label }) {
  return html`<label class="check"><input type="checkbox" checked=${value === true} aria-label=${label}
    onChange=${(e) => onChange(e.currentTarget.checked)} /><span>${value === true ? "yes" : "no"}</span></label>`;
}

// A word from a long list (actors, objects, songs...): typed with the browser's own suggestions (a datalist)
export function Combo({ value, onChange, list, listId, label, placeholder, known }) {
  const text = typeof value === "string" ? value : value === undefined || value === null ? "" : String(value);
  const ok = !text || (known ? known(text) : !list || list.includes(text));
  return html`<input class=${"in mono" + (ok ? "" : " bad")} list=${listId} aria-label=${label}
    placeholder=${placeholder} value=${text} spellcheck="false" title=${ok ? "" : text + " isn't one the runtime has"}
    onInput=${(e) => onChange(e.currentTarget.value)} />`;
}

export { Badge };
