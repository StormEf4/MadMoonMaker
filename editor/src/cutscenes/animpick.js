// The cutscene maker's animation library (README.md, "Cutscenes"): an act clip's animation chosen from every one the
// game has for its who (the runtime's library in runtime.json: Link's by group, a person's their look's), found by
// its group or by typing, each with its length and whether it loops; then how it plays: its speed, the part of it
// that plays (trimmed by its first and last frames), whether it loops and how it blends in. Every change is one step
// of the undo.
import { html, useMemo, useState } from "../lib/html.js";
import { Toggle, WordSlider } from "../people/easy-ui.js";
import { BLEND_MAX, FPS, SPEED_MAX, actSeconds, animGroups, animOf, animWords, animsOf, arr, round1 } from "./model.js";

const SHOWN_MAX = 160;  // matches listed at once (type to narrow them)
const secs = (frames, speed = 1) => `${round1(frames / FPS / (speed || 1))}s`;

// The list: the groups as chips (Link's), a search, and the matches as rows
export function AnimPicker({ look, value, onPick }) {
  const all = animsOf(look);
  const groups = look === "link" ? animGroups() : [];
  const chosen = animOf(look, value);
  const [group, setGroup] = useState(chosen && chosen.group ? chosen.group : "");
  const [query, setQuery] = useState("");
  const words = query.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const shown = useMemo(() => all.filter((a) => (!group || words.length || a.group === group) &&
    words.every((w) => animWords(a.name).toLowerCase().includes(w) || a.name.includes(w))), [all, group, query]);
  if (!all.length) {
    return html`<p class="ct-hint" data-anims="none">This runtime has no animation library: build it again
      (maker/build-runtime.sh) to choose from the game's animations.</p>`;
  }
  return html`<div class="ct-field ct-anims" data-anims=${look}>
    <span>${look === "link" ? `Link's animations (${all.length})` : `This look's animations (${all.length})`}</span>
    <input type="search" class="ct-anim-search" placeholder=${look === "link" ? "Find one: wave, sit, sword, fall..." :
      "Find one..."} value=${query} aria-label="Find an animation" onInput=${(e) => setQuery(e.currentTarget.value)} />
    ${groups.length ? html`<div class="ct-anim-groups" role="tablist">
      <button type="button" class=${"ct-chip" + (!group ? " on" : "")} onClick=${() => setGroup("")}
        data-group="">All</button>
      ${groups.map(([id, w]) => html`<button type="button" key=${id} data-group=${id}
        class=${"ct-chip" + (group === id ? " on" : "")} onClick=${() => setGroup(id)}>${w}
        <small>${all.filter((a) => a.group === id).length}</small></button>`)}
    </div>` : null}
    <div class="ct-anim-list" role="listbox" aria-label="Animations">
      ${shown.slice(0, SHOWN_MAX).map((a) => html`<button type="button" key=${a.name} role="option"
        aria-selected=${a.name === value} class=${"ct-anim" + (a.name === value ? " on" : "")} data-anim=${a.name}
        title=${`${animWords(a.name)}: ${a.frames} frames${a.loop ? ", loops" : ""}`} onClick=${() => onPick(a)}>
        <span>${animWords(a.name)}</span><small>${secs(a.frames)}${a.loop ? " \u21bb" : ""}</small></button>`)}
      ${shown.length > SHOWN_MAX ? html`<p class="ct-hint">...and ${shown.length - SHOWN_MAX} more: type to find
        one.</p>` : null}
      ${!shown.length ? html`<p class="ct-hint">None of them is called that.</p>` : null}
    </div>
  </div>`;
}

// An act clip's choices: its animation, and how it plays
export function ActPanel({ c, look, set }) {
  const a = animOf(look, c.act);
  const n = a ? a.frames : 1;
  const speed = typeof c.speed === "number" ? c.speed : 1;
  const first = typeof c.first_frame === "number" ? Math.min(c.first_frame, n - 1) : 0;
  const last = typeof c.last_frame === "number" ? Math.max(first, Math.min(c.last_frame, n - 1)) : n - 1;
  const loops = c.loop ?? (a ? a.loop : false);
  // An animation chosen: its own length, trim and loop (its speed kept)
  const pick = (anim) => {
    const next = { ...c, act: anim.name, first_frame: undefined, last_frame: undefined, loop: undefined };
    set({ act: anim.name, first_frame: undefined, last_frame: undefined, loop: undefined,
          seconds: actSeconds(look, next) ?? c.seconds ?? 2 }, "choose an animation");
  };
  const fit = actSeconds(look, c);
  return html`
    <${AnimPicker} look=${look} value=${c.act} onPick=${pick} />
    ${a ? html`<div class="ct-anim-now" data-anim-now=${a.name}><b>${animWords(a.name)}</b>
      <span>${n} frames, ${secs(n)} at the game's speed${a.loop ? ", made to loop" : ""}</span></div>` :
      c.act ? html`<p class="ct-hint ct-warn">"${animWords(c.act)}" isn't one of ${look === "link" ? "Link's" :
        "this look's"} animations: choose one above.</p>` : null}
    ${a ? html`
      <${WordSlider} name="speed" label="Speed" value=${speed} min=${0} max=${SPEED_MAX} step=${0.05}
        ends=${["Frozen", "Four times"]} words=${(v) => (v === 0 ? "Frozen on one frame" : v === 1 ? "The game's" :
          `\u00d7${v}`)} onChange=${(v) => set({ speed: v === 1 ? undefined : v })} />
      <${WordSlider} name="first_frame" label=${speed === 0 ? "The frame it holds" : "Starts from"} value=${first}
        min=${0} max=${n - 1} ends=${["Its start", "Its end"]} words=${(v) => `frame ${v} (${secs(v)})`}
        onChange=${(v) => set({ first_frame: v || undefined, last_frame: c.last_frame !== undefined && c.last_frame < v ?
          undefined : c.last_frame })} />
      ${speed > 0 ? html`<${WordSlider} name="last_frame" label="Ends at" value=${last} min=${first} max=${n - 1}
        ends=${["Sooner", "Its end"]} words=${(v) => `frame ${v} (${secs(v)})`}
        onChange=${(v) => set({ last_frame: v === n - 1 ? undefined : v })} />` : null}
      <${Toggle} name="loop" art="ct:act" label="Loop it (else it plays once and holds its last frame)" on=${loops}
        onChange=${(v) => set({ loop: v === a.loop ? undefined : v })} />
      <${WordSlider} name="blend" label="Blend in from what they did" value=${c.blend ?? 5} min=${0} max=${BLEND_MAX}
        ends=${["A cut", "Slow"]} words=${(v) => (v ? `${round1(v / FPS)}s` : "None: a cut")}
        onChange=${(v) => set({ blend: v === 5 ? undefined : v })} />
      ${fit !== null && Math.abs(fit - (c.seconds ?? fit)) > 0.05 ? html`<div class="ct-row"><button type="button"
        class="ct-btn ghost" data-act="fit" onClick=${() => set({ seconds: fit }, "fit the clip to its animation")}>
        Fit the clip to the animation (${fit}s)</button></div>` : null}
      <p class="ct-hint">It plays from the clip's start; after it, they keep its last frame (or keep looping) until
        their next walk or animation. Add a Pose clip over it to bend their joints your own way.</p>` : null}`;
}

export { arr };
