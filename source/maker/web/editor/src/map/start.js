// The Project view: the project's name and what it is; its start ("start": the project's own way in, most often a spawn
// of a scene of its own, as any way's: the forms' entrance picker), with what the choice means and the spawn shown on its
// scene's map; what Link begins with ("link": src/app/link.js); how its game begins and how time goes in it ("begin" and
// "clock": src/app/begins.js); the project's whole form one click away.
import { html, useEffect, useState } from "../lib/html.js";
import { useProblems } from "../checks.js";
import { BeginPick, ClockPick } from "../app/begins.js";
import { LinkPick, linkWords } from "../app/link.js";
import { PICKERS, Row, SchemaForm, TextInput } from "../forms/index.js";
import { navigate, select, useRouteState } from "../nav.js";
import { store, useProject } from "../store.js";
import { Button, Icon } from "../ui/index.js";

function StartPicker() {
  const start = useProject((p) => p && p.start);
  const scenes = useProject((p) => p && p.scenes) || [];
  const problems = useProblems("/start");
  const st = start && typeof start === "object" && typeof start.scene === "string" ? start : null;
  const i = st ? scenes.findIndex((s) => s && s.name === st.scene) : -1;
  const spawns = i >= 0 && Array.isArray(scenes[i].spawns) ? scenes[i].spawns : [];
  const spawn = st && Number.isInteger(st.spawn) ? st.spawn : 0;
  const sp = spawns[spawn];
  const where = sp && typeof sp === "object" ? `, in ${sp.room === undefined ? "its first room" : sp.room}` +
    `${Array.isArray(sp.cell) ? `, cell (${sp.cell[0]}, ${sp.cell[1]})` : ""}${sp.name ? ` (${sp.name})` : ""}` : "";
  const game = start && typeof start === "object" && "game" in start;
  // (the same choice as every way's: a spawn of the project's, an entrance of the game's, or back out)
  const words = st ? html`Your project begins in <b>${st.scene}</b> at spawn ${spawn}${where}.` :
    game ? html`Your project begins at the game's entrance <b>${start.game}</b>, spawn ${start.spawn || 0}.` :
    start === "back" ? "Back out the way Link came in: a start with no spawn of its own. Choose a spawn of one of " +
      "your scenes for the project's way in." :
    "No start chosen: choose the scene and spawn your project begins at.";
  return html`<section class="map-start" data-ptr="/start" aria-label="where the project begins">
    <h3>Where it begins</h3>
    <div class="map-start-pick">
      <${PICKERS.entrance} value=${start} onChange=${(v) => store.set("/start", v, "change the start")} />
      ${i >= 0 ? html`<${Button} small icon="link" title="Show it on the scene's map" onClick=${() => {
        navigate(`/scenes/${i}`);
        select(`/scenes/${i}/spawns/${spawn}`);
      }}>Show it on the map<//>` : null}
    </div>
    <p class="map-start-words">${words}${" "}${START_WORDS}</p>
    ${problems.length ? html`<ul class="f-problems">${problems.map((d, k) => html`<li key=${k} class=${d.level}>
      <span>${d.message}</span></li>`)}</ul>` : null}
  </section>`;
}

const START_WORDS = "Play from the start (Play, at the top) begins here, and so does a new file of a game that begins " +
  "in your dungeon. In one that begins in Clock Town or as the game does, a player comes into your project by its " +
  "doors in the game's rooms (Places).";

// What Link begins with, folded up: said in a few words, and open where a link or a problem leads to it
function LinkSection() {
  const words = useProject(linkWords);
  const problems = useProblems("/link");
  const route = useRouteState();
  const wanted = String(route.focus || "").startsWith("/link");
  const [open, setOpen] = useState(wanted);
  useEffect(() => wanted && setOpen(true), [wanted, route]);
  return html`<section class="map-start" data-ptr="/link" aria-label="what Link begins with">
    <h3>What Link begins with</h3>
    <p class="map-start-words">${words}</p>
    ${problems.length ? html`<ul class="f-problems">${problems.map((d, k) => html`<li key=${k} class=${d.level}>
      <span>${d.message}</span></li>`)}</ul>` : null}
    <button type="button" class="map-more-toggle" aria-expanded=${open} data-link-toggle onClick=${() => setOpen(!open)}>
      <${Icon} name="right" size=${12} /> ${open ? "Put it away" : "Choose it"}</button>
    ${open ? html`<${LinkPick} />` : null}
  </section>`;
}

export function ProjectView({ ptr }) {
  const name = useProject((p) => p && p.name);
  const about = useProject((p) => p && p.about);
  const [more, setMore] = useState(false);
  return html`<div class="map-project" data-ptr="">
    <${Row} ptr="/name" label="Name" problems=${useProblems("/name", true)}>
      <${TextInput} value=${name} label="the project's name" onChange=${(t) => store.set("/name", t, "rename the project")} />
    <//>
    <${Row} ptr="/about" label="About" problems=${useProblems("/about", true)} help="What it is, in a line or two">
      <${TextInput} multiline value=${about} label="what it is" onChange=${(t) => store.set("/about", t, "edit about")} />
    <//>
    <${StartPicker} />
    <${LinkSection} />
    <section class="map-start" data-ptr="/begin" aria-label="how its game begins">
      <h3>How its game begins</h3>
      <${BeginPick} />
    </section>
    <section class="map-start" data-ptr="/clock" aria-label="how time goes in it">
      <h3>How time goes in it</h3>
      <${ClockPick} />
    </section>
    <div class="map-more">
      <button type="button" class="map-more-toggle" aria-expanded=${more} onClick=${() => setMore(!more)}>
        <${Icon} name="right" size=${12} /> All of the project's fields</button>
      ${more ? html`<${SchemaForm} ptr="" />` : null}
    </div>
  </div>`;
}
