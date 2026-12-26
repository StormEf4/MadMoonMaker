// The cutscene maker's views (README.md, "Cutscenes"): the project's cutscenes (each a card: its room, what starts
// it, its length and its clips in a strip; a new one made in two choices), and a cutscene as an editor of films: the
// preview above (through the film's camera, or looked round), the chosen clip's panel beside it (with nothing chosen,
// the recipes and what starts it), and the timeline below with its transport: play and pause (Space), to the start,
// the time, a track added, the zoom and Snap. Playing stops where a box waits for the player, as the game does. Its
// other face is the puppet studio (puppetstudio.js), a tab beside the timeline: stop motion, a picture at a time.
import { html, useEffect, useRef, useState } from "../lib/html.js";
import { join } from "../lib/pointer.js";
import { navigate } from "../nav.js";
import { store, useProject } from "../store.js";
import { Art } from "../ui/art.js";
import { sfx } from "../ui/sfx.js";
import { tipProps } from "../ui/tip.js";
import { EzSection, Tiles, Toggle, undoToast } from "../people/easy-ui.js";
import { pretty, roomName } from "../easy/words.js";
import { KINDS, KIND_WORDS, RECIPES, addMove, applyRecipe, arr, clipAt, clipSeconds, deleteCutscene, doorsOf, ensureTrack,
         eventsOf, filmAt, freshCutsceneName, lengthOf, newTrack, obj, peopleOf, renameCutscene, round1, sceneIndex,
         setTriggerSpot, waitsOf, whoWords } from "./model.js";
import { Timeline, timeWords } from "./timeline.js";
import { Stage } from "./stage.js";
import { ClipPanel } from "./inspector.js";
import { MovePicker } from "./movepick.js";
import { PuppetStudio } from "./puppetstudio.js";

const STARTS = [
  { id: "event", label: "Link steps on a spot", art: "ct:spot", tip: "It plays when Link walks onto a spot you choose" },
  { id: "enter", label: "Link comes into the room", art: "ct:enter", tip: "It plays as Link comes into its room" },
  { id: "door", label: "Link comes in by a door", art: "ct:door", tip: "It plays as Link comes in through one door" },
];
const startOf = (cs) => (cs.plays && typeof cs.plays === "object" ? "door" : cs.plays || "event");

export function startWords(p, cs) {
  const s = startOf(cs);
  const room = pretty(cs.room || "the room");
  if (s === "enter") return `As Link comes into ${room}`;
  if (s === "door") {
    const d = doorsOf(p, cs.scene, cs.room).find((x) => x.k === obj(cs.plays).door);
    return d && d.other ? `As Link comes into ${room} from ${pretty(d.other)}` : `As Link comes in by a door of ${room}`;
  }
  return eventsOf(p, cs.name).length ? `When Link steps on its spot in ${room}` : "When Link steps on a spot (not chosen yet)";
}

// ------------------------------------------------------------------------------------------------ the list
function rooms(p) {
  const out = [];
  arr(obj(p).scenes).forEach((s, si) => arr(s && s.rooms).forEach((r, ri) => {
    if (r && r.name && s.name) out.push({ id: `${si}/${ri}`, scene: s.name, room: r.name,
                                         words: `${pretty(s.name)}: ${roomName(r, ri)}` });
  }));
  return out;
}

function Strip({ cs }) {
  const len = lengthOf(cs);
  return html`<div class="ct-strip" aria-hidden="true">${arr(cs.tracks).map((tr, ti) => html`<div key=${ti}
    class=${"ct-strip-row ct-k-" + (tr && tr.kind)}>${arr(tr && tr.clips).map((c, ci) => html`<i key=${ci} style=${{
      left: `${(clipAt(c) / len) * 100}%`, width: `${Math.max(1.5, (clipSeconds(tr.kind, c, tr) / len) * 100)}%` }} />`)}
  </div>`)}</div>`;
}

export function CutscenesView() {
  const project = useProject();
  const list = arr(obj(project).cutscenes);
  const places = rooms(project);
  const [where, setWhere] = useState(null);
  const [start, setStart] = useState("event");
  const at = places.find((r) => r.id === where) || places[0];
  const make = () => {
    if (!at) return;
    const name = freshCutsceneName(project, "cutscene");
    let plays = start;
    if (start === "door") {
      const d = doorsOf(project, at.scene, at.room)[0];
      plays = d ? { door: d.k } : "enter";
    }
    const cs = { name, scene: at.scene, room: at.room, plays, once: true, skip: true,
                 tracks: [newTrack("camera"), newTrack("words"), newTrack("actor", "link")] };
    const i = list.length;
    store.batch("make a cutscene", () => {
      store.set("/cutscenes", [...list, cs]);
    });
    sfx("place");
    navigate(`/cutscenes/${i}`);
  };
  return html`<div class="ct ct-list-view" data-view="cutscenes">
    <header class="ct-list-head"><${Art} name="ct:film" size=${56} />
      <div><h2>Cutscenes</h2><p>Little films that play in your game: the camera moves, people walk and talk, the screen
        fades, music plays. Make one, then lay out what happens on its timeline.</p></div></header>
    <div class="ct-cards">
      ${list.map((cs, i) => html`<div class="ct-card" key=${i} data-cutscene=${i}>
        <button type="button" class="ct-card-open" onClick=${() => {
            sfx("open");
            navigate(`/cutscenes/${i}`);
          }}>
          <span class="ct-card-title"><${Art} name="ct:film" size=${30} />${pretty(cs && cs.name)}</span>
          <span class="ct-card-note">${startWords(project, obj(cs))} \u00b7 ${timeWords(lengthOf(obj(cs)))}</span>
          <${Strip} cs=${obj(cs)} />
        </button>
        <button type="button" class="ct-ib" title="Delete this cutscene (Undo brings it back)" data-delete=${i}
          onClick=${() => {
            deleteCutscene(`/cutscenes/${i}`);
            sfx("erase");
            undoToast(`${pretty(cs && cs.name)} deleted.`);
          }}>\u2715</button>
      </div>`)}
    </div>
    <${EzSection} title="Make a cutscene" name="make" help="Choose where it happens and what starts it.">
      ${places.length ? html`<label class="ct-field" data-field="room"><span>Where it happens</span>
        <select value=${at ? at.id : ""} onChange=${(e) => setWhere(e.currentTarget.value)}>
          ${places.map((r) => html`<option value=${r.id}>${r.words}</option>`)}</select></label>
        <${Tiles} label="What starts it" options=${STARTS} value=${start} onPick=${setStart} size=${44} />
        <button type="button" class="ct-btn big" data-act="make" onClick=${make}><${Art} name="ct:film" size=${24} />
          Make it</button>` : html`<p class="ct-hint">Make a room first: a cutscene happens in one.</p>`}
    </${EzSection}>
  </div>`;
}

// ------------------------------------------------------------------------------------------------ one cutscene
function StartPanel({ ptr, cs, project, time, pick, setSel, openStudio, fx, setFx }) {
  const [doer, setDoer] = useState("link");
  const people = peopleOf(project, cs.scene);
  const [person, setPerson] = useState(null);
  const who = people.find((p) => p.name === person) ? person : people[0] ? people[0].name : null;
  const start = startOf(cs);
  const doors = doorsOf(project, cs.scene, cs.room);
  const events = eventsOf(project, cs.name);
  const setPlays = (id) => {
    const plays = id === "door" ? { door: doors.length ? doors[0].k : 0 } : id;
    store.set(join(ptr, "plays"), plays, "change what starts it");
  };
  return html`<div class="ct-panel" data-start-panel>
    <${EzSection} title="Quick starts" name="recipes"
      help=${`Each adds a few clips at the playhead (${timeWords(time)}), ready to change.`}>
      ${people.length > 1 ? html`<label class="ct-field" data-field="person"><span>With</span>
        <select value=${who} onChange=${(e) => setPerson(e.currentTarget.value)}>${people.map((p) => html`<option
          value=${p.name}>${pretty(p.name)}</option>`)}</select></label>` : null}
      <div class="ct-recipes">${RECIPES.map((r) => {
        const off = r.needs === "person" && !who;
        return html`<button type="button" class="ct-recipe" key=${r.id} data-recipe=${r.id} disabled=${off}
          ...${tipProps(off ? "Put a person in this cutscene's dungeon first" : r.tip, "left")}
          onClick=${() => {
            applyRecipe(ptr, r, time, who);
            sfx("place");
            undoToast(`${r.label} added.`);
          }}><${Art} name=${r.art} size=${40} /><span>${r.label}</span></button>`;
      })}</div>
    </${EzSection}>
    <${EzSection} title="Ready animations" name="animations"
      help=${`Click one and ${whoWords(doer)} does it from the playhead (${timeWords(time)}).`}>
      ${people.length ? html`<label class="ct-field" data-field="doer"><span>Who</span>
        <select value=${doer} onChange=${(e) => setDoer(e.currentTarget.value)}><option value="link">Link</option>
          ${people.map((p) => html`<option value=${p.name}>${pretty(p.name)}</option>`)}</select></label>` : null}
      <${MovePicker} fx=${fx} setFx=${setFx} onPick=${(m) => {
        setSel(addMove(ptr, doer, m, round1(time), fx));
        sfx("place");
        undoToast(`${m.words} added.`);
      }} />
    </${EzSection}>
    <${EzSection} title="Puppets" name="puppets"
      help="Stop motion: pose Link and the people like dolls, a picture at a time.">
      <button type="button" class="ct-btn" data-act="puppets" onClick=${() => openStudio(null)}><${Art} name="ct:puppet"
        size=${24} />Open the puppet studio</button>
    </${EzSection}>
    <${EzSection} title="What starts it" name="starts">
      <${Tiles} label="What starts it" options=${STARTS} value=${start} onPick=${setPlays} size=${40} />
      ${start === "event" ? html`<div class="ct-row">
        <span class="ct-hint">${events.length ? `Link sets it off at a spot in ${pretty(events[0].room.name)}.` :
          "Choose the spot Link sets it off at."}</span>
        <button type="button" class="ct-btn" data-act="choose-spot" onClick=${() => pick("The spot Link sets it off at",
          (pos) => setTriggerSpot(store.project, obj(store.get(ptr)), pos))}>${events.length ? "Move the spot" :
          "Choose the spot"}</button></div>` : null}
      ${start === "door" ? doors.length ? html`<label class="ct-field" data-field="door"><span>The door</span>
        <select value=${obj(cs.plays).door} onChange=${(e) => store.set(join(ptr, "plays"),
          { door: Number(e.currentTarget.value) }, "choose the door")}>
          ${doors.map((d) => html`<option value=${d.k}>The door from ${pretty(d.other || "outside")}</option>`)}
        </select></label>` : html`<p class="ct-hint">${pretty(cs.room)} has no door yet: draw one on the map.</p>` : null}
      <${Toggle} name="once" art="ct:film" label="Only the first time" on=${cs.once !== false}
        onChange=${(v) => store.set(join(ptr, "once"), v, "change how often it plays")} />
      <${Toggle} name="skip" art="ct:film" label="The player can skip it with Start" on=${cs.skip !== false}
        onChange=${(v) => store.set(join(ptr, "skip"), v, "change whether it skips")} />
    </${EzSection}>
    <${EzSection} title="How to" name="howto">
      <ul class="ct-help">
        <li>Double-click in a track to add a clip there, or use a track's + to add one at the playhead.</li>
        <li>Drag a clip to move it; drag its edges to make it longer or shorter.</li>
        <li>Click a clip to change it here. Delete takes it out; Ctrl+Z undoes anything.</li>
        <li>Space plays and pauses. Drag along the ruler to scrub.</li>
      </ul>
    </${EzSection}>
  </div>`;
}

export function CutsceneView({ ptr }) {
  const project = useProject();
  const cs = obj(useProject((p) => {
    const k = ptr.split("/")[2];
    return arr(obj(p).cutscenes)[Number(k)];
  }));
  const [time, setTimeRaw] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [waiting, setWaiting] = useState(false);
  const [sel, setSelRaw] = useState(null);
  const [zoom, setZoom] = useState(80);
  const [snap, setSnap] = useState(true);
  const [free, setFree] = useState(false);
  const [picking, setPicking] = useState(null);  // {label, fn}
  const [naming, setNaming] = useState(null);
  const [studio, setStudio] = useState(false);   // the puppet studio is up
  const [puppets, setPuppets] = useState(null);  // the film open in it ({t, c}), or null: the first
  const [fx, setFx] = useState(true);            // an epic animation brings its flashes, shakes and sounds
  const stage = useRef(null);
  const root = useRef(null);
  const length = lengthOf(cs);
  const si = sceneIndex(project, cs.scene);

  const setTime = (t) => {
    setTimeRaw(Math.max(0, t));
    setWaiting(false);
  };
  const setSel = (s) => {
    setSelRaw(s);
    if (s) setPicking(null);
  };
  // A clip chosen that's gone (an undo, a delete): nothing chosen
  const tracks = arr(cs.tracks);
  const chosen = sel && tracks[sel.t] && arr(tracks[sel.t].clips)[sel.c] ? sel : null;

  // Playing: the clock on at the game's speed, stopping where a box waits and at the end
  const clock = useRef({ time, waits: [] });
  clock.current.time = time;
  useEffect(() => {
    if (!playing) return undefined;
    let last = performance.now(), raf = 0;
    const from = clock.current.time;
    const waits = waitsOf(cs).filter((w) => w > from + 1e-3);
    const tick = (now) => {
      const t = clock.current.time + (now - last) / 1000;
      last = now;
      const w = waits.find((x) => x <= t);
      if (w !== undefined) {
        setTimeRaw(w);
        setPlaying(false);
        setWaiting(true);
        return;
      }
      if (t >= length) {
        setTimeRaw(length);
        setPlaying(false);
        return;
      }
      setTimeRaw(t);
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [playing]);

  const play = () => {
    if (playing) {
      setPlaying(false);
      return;
    }
    if (time >= length - 1e-3) setTimeRaw(0);
    setWaiting(false);
    setPicking(null);
    setFree(false);
    setPlaying(true);
  };

  useEffect(() => {
    const key = (e) => {
      if (e.key !== " " || e.ctrlKey || e.metaKey || e.altKey) return;
      if (!root.current || !document.contains(root.current) || root.current.dataset.mode === "puppets") return;
      if (e.target.closest && e.target.closest("input, textarea, select, button, [contenteditable]")) return;
      e.preventDefault();
      playRef.current();
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, []);
  const playRef = useRef(play);
  playRef.current = play;

  if (!cs.name) return html`<div class="ct"><p>This cutscene isn't there any more.</p></div>`;
  const film = filmAt(project, cs, time);
  const pick = (label, fn) => {
    setPlaying(false);
    setPicking({ label, fn });
  };
  const addTrack = (kind, who) => {
    const ti = store.batch("add a track", () => ensureTrack(ptr, kind, who));
    sfx("place");
    return ti;
  };
  const openStudio = (film) => {
    setPlaying(false);
    setPicking(null);
    setPuppets(film);
    setStudio(true);
    sfx("open");
  };
  const people = peopleOf(project, cs.scene);
  const hasMoves = (who) => tracks.some((t) => t && t.kind === "actor" && (t.who || "link") === who);

  return html`<div class=${"ct ct-edit" + (studio ? " puppets" : "")} ref=${root} data-view="cutscene"
    data-mode=${studio ? "puppets" : "timeline"} data-ptr=${ptr}>
    <header class="ct-head">
      <button type="button" class="ct-back" onClick=${() => navigate("/cutscenes")}>\u2039 All cutscenes</button>
      <${Art} name="ct:film" size=${34} />
      ${naming !== null ? html`<input class="ct-name" value=${naming} aria-label="Its name" autoFocus
          onInput=${(e) => setNaming(e.currentTarget.value)}
          onBlur=${() => {
            const to = naming.trim().replace(/\s+/g, "_");
            if (to && to !== cs.name) renameCutscene(ptr, cs.name, to);
            setNaming(null);
          }} onKeyDown=${(e) => (e.key === "Enter" || e.key === "Escape") && e.currentTarget.blur()} />` :
        html`<h2 class="ct-name"><button type="button" title="Click to change its name" data-rename
          onClick=${() => setNaming(cs.name)}>${pretty(cs.name)} <span aria-hidden="true">\u270e</span></button></h2>`}
      <span class="ct-head-note">${startWords(project, cs)} \u00b7 ${timeWords(length)}</span>
      <div class="ct-modes" role="tablist" aria-label="How to make it">
        <button type="button" role="tab" aria-selected=${!studio} class=${studio ? "" : "on"} data-mode-tab="timeline"
          title="The whole film: the camera, words, moves and sounds over time" onClick=${() => setStudio(false)}><${Art}
          name="ct:film" size=${20} />Timeline</button>
        <button type="button" role="tab" aria-selected=${studio} class=${studio ? "on" : ""} data-mode-tab="puppets"
          title="Stop motion: pose the dolls, a picture at a time" onClick=${() => !studio && openStudio(chosen &&
          tracks[chosen.t].kind === "puppet" ? chosen : null)}><${Art} name="ct:puppet" size=${20} />Puppets</button>
      </div>
    </header>
    ${studio ? html`<${PuppetStudio} ptr=${ptr} cs=${cs} project=${project} si=${si} at=${round1(time)} film=${puppets}
      setFilm=${setPuppets} fx=${fx} setFx=${setFx} close=${(t) => {
        setStudio(false);
        setTime(t);
      }} />` : html`
    <div class="ct-main">
      <div class="ct-stage-box">
        <${Stage} project=${project} film=${film} si=${si} through=${!free && !picking} stageRef=${stage}
          picking=${picking ? picking.label : null} waiting=${waiting} onFree=${(f) => {
            setFree(f);
            setPlaying(false);
          }} onPick=${(pos) => {
            const p = picking;
            setPicking(null);
            if (p && pos) {
              p.fn(pos);
              sfx("place");
            }
          }} />
      </div>
      <aside class="ct-side">
        ${chosen ? html`<${ClipPanel} ptr=${ptr} cs=${cs} project=${project} sel=${chosen} setSel=${setSel} time=${time}
          setTime=${setTime} stage=${stage} pick=${pick} openStudio=${openStudio} fx=${fx} setFx=${setFx} />` : html`<${StartPanel} ptr=${ptr} cs=${cs} project=${project}
          time=${time} pick=${pick} setSel=${setSel} openStudio=${openStudio} fx=${fx} setFx=${setFx} />`}
      </aside>
    </div>
    <div class="ct-transport">
      <button type="button" class="ct-tbtn" data-act="to-start" title="To the start (Home)" onClick=${() => {
        setPlaying(false);
        setTime(0);
      }}>\u23ee</button>
      <button type="button" class=${"ct-tbtn play" + (playing ? " on" : "")} data-act="play" aria-pressed=${playing}
        title=${playing ? "Pause (Space)" : "Play (Space)"} onClick=${play}>${playing ? "\u23f8" : "\u25b6"}</button>
      <span class="ct-time" data-time=${round1(time)}>${timeWords(time)} <small>of ${timeWords(length)}</small></span>
      <span class="ct-add">
        <span class="ct-add-label">Add a track:</span>
        ${KINDS.filter((k) => k !== "actor" && k !== "puppet").map((k) => html`<button type="button" class="ct-chip" key=${k}
          data-add-track=${k} title=${`Add a ${KIND_WORDS[k].toLowerCase()} track`}
          onClick=${() => {
            const list = arr(store.get(join(ptr, "tracks")));
            store.set(join(ptr, "tracks"), [...list, newTrack(k)], "add a track");
            sfx("place");
          }}><${Art} name=${"ct:" + k} size=${18} />${KIND_WORDS[k]}</button>`)}
        ${[{ name: "link" }, ...people].filter((p) => !hasMoves(p.name)).map((p) => html`<button type="button"
          class="ct-chip" key=${p.name} data-add-track=${"actor:" + p.name} title=${`What ${whoWords(p.name)} does`}
          onClick=${() => addTrack("actor", p.name)}><${Art} name=${p.name === "link" ? "ct:link" : "ct:person"}
          size=${18} />${whoWords(p.name)}</button>`)}
      </span>
      <label class="ct-zoom" title="Zoom the timeline"><span>Zoom</span><input type="range" min="12" max="240"
        value=${zoom} onInput=${(e) => setZoom(Number(e.currentTarget.value))} /></label>
      <button type="button" class=${"ct-chip" + (snap ? " on" : "")} aria-pressed=${snap} data-act="snap"
        title="Clips snap to the playhead, each other and the half seconds" onClick=${() => setSnap(!snap)}>Snap</button>
    </div>
    <${Timeline} ptr=${ptr} cs=${cs} project=${project} time=${time} setTime=${(t) => {
        setPlaying(false);
        setTime(t);
      }} sel=${chosen} setSel=${setSel} zoom=${zoom} snap=${snap} openStudio=${openStudio} />`}
  </div>`;
}
