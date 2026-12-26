// The project's own settings (EASY.md: the project is never a form in simple mode): a small dialog from the menu with
// its name, what it's about, where Link starts ("the start point in the Entry room", with "Show me", which goes to that
// room and chooses it there), what he begins with (src/app/link.js, a dialog of its own), how its game begins and how
// time goes in it (src/app/begins.js). Each edit is one step of the undo, through the store.
import { html } from "../lib/html.js";
import { useProblems } from "../checks.js";
import { BeginPick, ClockPick } from "../app/begins.js";
import { linkWords, openLink } from "../app/link.js";
import { navigate } from "../nav.js";
import { store, useProject } from "../store.js";
import { Art } from "../ui/art.js";
import { sfx } from "../ui/sfx.js";
import { Dialog } from "./dialog.js";
import { plainHint } from "./hints.js";
import { closeDialog } from "./state.js";
import { roomName, sceneTitle } from "./words.js";

const arr = (v) => (Array.isArray(v) ? v : []);

// Every start point of the project's dungeons: {scene (name), spawn (its number), si, ri, words}
export function startPoints(p) {
  const out = [];
  const many = arr(p && p.scenes).length > 1;
  arr(p && p.scenes).forEach((s, si) => {
    const rooms = arr(s && s.rooms);
    arr(s && s.spawns).forEach((sp, k) => {
      if (!sp || typeof sp !== "object") return;
      const ri = typeof sp.room === "string" ? rooms.findIndex((r) => r && r.name === sp.room) :
        typeof sp.room === "number" ? sp.room : 0;
      const name = ri >= 0 && rooms[ri] ? roomName(rooms[ri], ri) : "";
      const room = !name ? "a room" : /^room\b/i.test(name) ? name : `the ${name} room`;  // (Room 2; the Entry room)
      const twice = arr(s.spawns).filter((o) => o && o.room === sp.room).length > 1;
      out.push({ scene: s && s.name, spawn: k, si, ri, words: `The start point in ${room}${twice ? ` (${k + 1})` :
        ""}${many ? `, ${sceneTitle(p, si)}` : ""}` });
    });
  });
  return out;
}

export function SettingsDialog() {
  const p = useProject();
  const name = typeof (p && p.name) === "string" ? p.name : "";
  const about = typeof (p && p.about) === "string" ? p.about : "";
  const start = p && p.start;
  const points = startPoints(p);
  const st = start && typeof start === "object" && typeof start.scene === "string" ? start : null;
  const at = st ? points.findIndex((x) => x.scene === st.scene && x.spawn === (Number.isInteger(st.spawn) ?
    st.spawn : 0)) : -1;
  const problems = useProblems("/start");
  const show = () => {
    const pt = points[at];
    if (!pt) return;
    closeDialog();
    sfx("pick");
    navigate(pt.ri >= 0 ? `/scenes/${pt.si}/rooms/${pt.ri}` : `/scenes/${pt.si}`,
             { focus: `/scenes/${pt.si}/spawns/${pt.spawn}` });
  };
  return html`<${Dialog} id="ez-settings" title="Your project" onClose=${closeDialog} class="ez-settings">
    <label class="ez-field"><span>Its name</span>
      <input class="ez-input" id="ez-set-name" value=${name} maxlength="80" placeholder="Name your dungeon"
        onInput=${(e) => store.set("/name", e.currentTarget.value, "rename the project")} /></label>
    <label class="ez-field"><span>What it's about</span>
      <textarea class="ez-input" id="ez-set-about" rows="3" placeholder="A line or two for the people who play it"
        value=${about} onInput=${(e) => store.set("/about", e.currentTarget.value, "edit what it's about")} />
    </label>
    <div class="ez-field"><span id="ez-set-start-label">Where Link starts</span>
      <div class="ez-start-box">
        <div class="ez-start">
          <${Art} name="ui:start" size=${30} />
          <select class="ez-input" id="ez-set-start" aria-labelledby="ez-set-start-label" value=${at >= 0 ? String(at) :
            ""} onChange=${(e) => {
              const pt = points[+e.currentTarget.value];
              if (pt) store.set("/start", { scene: pt.scene, spawn: pt.spawn }, "change where Link starts");
            }}>
            ${at < 0 ? html`<option value="">${start === "back" ? "Where he came in" : start && start.game ?
              "At a door of the game's" : "Choose a start point"}</option>` : null}
            ${points.map((pt, i) => html`<option key=${i} value=${String(i)}>${pt.words}</option>`)}
          </select>
          <button type="button" class="ez-btn" id="ez-show-start" disabled=${at < 0} onClick=${show}>
            <${Art} name="ui:show-me" size=${18} />Show me</button>
        </div>
        ${problems.length ? html`<ul class="ez-field-hints">${problems.map((d, i) => html`<li key=${i}>
          <${Art} name=${d.level === "error" ? "ui:hint-error" : "ui:hint-warn"} size=${18} />
          ${plainHint(d, p).text}</li>`)}</ul>` : null}
      </div>
    </div>
    <div class="ez-field"><span>What Link begins with</span>
      <div class="ez-start-box"><div class="ez-start">
        <${Art} name="item:chest" size=${30} /><p class="ez-start-has">${linkWords(p)}</p>
        <button type="button" class="ez-btn" id="ez-set-link" onClick=${openLink}>Choose</button></div></div>
    </div>
    <div class="ez-field"><span>How your game begins</span><${BeginPick} /></div>
    <div class="ez-field"><span>How time goes</span><${ClockPick} /></div>
    <div class="ez-dialog-foot"><button type="button" class="ez-btn ez-primary" onClick=${closeDialog}>Done</button></div>
  <//>`;
}
