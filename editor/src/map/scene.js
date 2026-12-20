// The scene view (DESIGN.md, Round 2, "map"): a scene's settings (its title card, kind, music, sky), its map
// (MapPlan: rooms moved by dragging, ways and spawns added, moved and deleted) or the whole scene in 3D (Room3D, from
// makerkit/preview.py), the keys and what they open, its ways, spawns and exits, and the check's problems in it.
import { html, useEffect, useMemo, useRef, useState } from "../lib/html.js";
import { get, join, under } from "../lib/pointer.js";
import { useProblems } from "../checks.js";
import { SchemaForm, Select, fresh } from "../forms/index.js";
import { kit } from "../kit.js";
import { lists, manifest } from "../manifest.js";
import { navigate, select, useRouteState, useSelection } from "../nav.js";
import { store, useProject } from "../store.js";
import { MessageEditor } from "../text/editor.js";
import { messageBox } from "../text/layout.js";
import { MessagePreview } from "../text/preview.js";
import { Room3D } from "../rooms/room3d.js";
import { Button, Icon, Tabs } from "../ui/index.js";
import * as act from "./actions.js";
import * as g from "./geometry.js";
import { MapPlan, WAY_COLOURS, WAY_WORDS, lockOf } from "./plan.js";

export const KIND_WORDS = {
  dungeon: ["A dungeon", "The dungeon keep (floor switches, push blocks and pots need it), a dungeon's camera and sound"],
  normal: ["Out in the world", "A field's or a town's rooms, camera and sound"],
  indoors: ["Indoors", "A house's rooms, camera and sound"],
};

// A song's name for a maker: NA_BGM_CLOCK_TOWN_DAY_2 is "Clock town day 2"
export const songWords = (s) => (s ? s.replace(/^NA_BGM_/, "").toLowerCase().replace(/_/g, " ")
  .replace(/^./, (c) => c.toUpperCase()) : "No music");

const textOf = (m) => (typeof m === "string" ? m : m && typeof m.text === "string" ? m.text : "");

// A compact field of the scene's head: its label, its control and its problems (data-ptr: where a problem's click
// lands)
function HeadField({ ptr, label, help, children, wide }) {
  const problems = useProblems(ptr);
  const worst = problems.some((d) => d.level === "error") ? " has-error" : problems.length ? " has-warning" : "";
  return html`<div class=${"map-field" + worst + (wide ? " wide" : "")} data-ptr=${ptr} title=${help || ""}>
    <span class="map-field-label">${label}</span>
    <div class="map-field-control">${children}</div>
    ${problems.length ? html`<ul class="f-problems">${problems.map((d, k) => html`<li key=${k} class=${d.level}>
      <${Icon} name=${d.level === "error" ? "error" : "warn"} size=${13} /><span>${d.message}</span></li>`)}</ul>` : null}
  </div>`;
}

// The scene's settings: its title card (a message of the project's, chosen or made here, its words edited where
// they're shown), its kind, its music and its sky
function SceneSettings({ ptr, scene }) {
  const text = useProject((p) => p && p.text);
  const project = useProject();
  const [editing, setEditing] = useState(false);
  const names = Object.keys(text || {});
  const title = scene.title;
  const has = typeof title === "string" && names.includes(title);
  const kind = scene.kind === undefined ? "dungeon" : scene.kind;
  const songs = [null, ...lists.songs];
  const add = () => {
    const name = fresh(names, (typeof scene.name === "string" ? scene.name : "scene") + "_title");
    store.batch("new title card", () => {
      if (!text || typeof text !== "object") store.set("/text", {});
      store.insert(join("/text", name), "A New Place");
      store.set(join(ptr, "title"), name);
    });
    setEditing(true);
  };
  const box = has ? messageBox(project, title) : "title";
  const words = has ? textOf(text[title]) : "";
  const setWords = (t) => {
    const m = text[title];
    store.set(m && typeof m === "object" ? join("/text", title, "text") : join("/text", title), t,
              "edit the title card");
  };
  return html`<div class="map-head">
    <div class="map-head-fields">
      <${HeadField} ptr=${join(ptr, "title")} label="Title card" wide
          help="The message shown as Link comes in: the scene's title card">
        <${Select} options=${names} value=${title} blank="(no title card)" label="title card"
          onChange=${(n) => store.set(join(ptr, "title"), n, "choose the title card")} />
        <${Button} small icon="plus" title="Write a new message for the title card" onClick=${add} />
        ${has ? html`<${Button} small kind=${editing ? "primary" : "plain"} onClick=${() => setEditing(!editing)}
          title="Edit the title card's words here">${editing ? "Done" : "Edit the words"}<//>` : null}
      <//>
      <${HeadField} ptr=${join(ptr, "kind")} label="Kind" help=${(KIND_WORDS[kind] || [])[1]}>
        <${Select} options=${Object.keys(KIND_WORDS)} labels=${Object.values(KIND_WORDS).map((k) => k[0])}
          value=${kind} label="kind" onChange=${(k) => store.set(join(ptr, "kind"), k, "change the scene's kind")} />
      <//>
      <${HeadField} ptr=${join(ptr, "music")} label="Music" help="The song that plays in it (one of the game's)">
        <${Select} options=${songs} labels=${songs.map(songWords)} value=${scene.music === undefined ? null :
          scene.music} label="music" onChange=${(s) => store.set(join(ptr, "music"), s, "change the music")} />
      <//>
      <${HeadField} ptr=${join(ptr, "outdoor")} label="Sky"
          help="Under the game's sky: its rooms open above unless they say otherwise, lit through the day">
        <label class="check"><input type="checkbox" checked=${scene.outdoor === true} aria-label="under the sky"
          onChange=${(e) => store.set(join(ptr, "outdoor"), e.currentTarget.checked, "change the sky")} />
          <span>${scene.outdoor === true ? "under the sky" : "a roof over it"}</span></label>
      <//>
    </div>
    ${has && !editing ? html`<div class="map-title-card" title="The title card as the game shows it">
      <${MessagePreview} text=${words} box=${box} manifest=${manifest} name=${title} scale=${1} /></div>` : null}
    ${has && editing ? html`<div class="map-title-edit"><${MessageEditor} name=${title} text=${words} box=${box}
      manifest=${manifest} onChange=${setWords} scale=${1.5} /></div>` : null}
  </div>`;
}

// The whole scene in 3D, as the game will draw it (makerkit/preview.py's scene, drawn again after each change)
function Scene3D({ i, selected }) {
  const scene = useProject((p) => get(p, `/scenes/${i}`));
  const [answer, setAnswer] = useState(null);
  const [error, setError] = useState(null);
  const box = useRef(null);
  useEffect(() => {
    let live = true;
    const t = setTimeout(() => {
      kit.call("preview.scene", store.project, i).then((a) => {
        if (!live) return;
        setAnswer(a);
        setError(null);
      }, (e) => live && setError(e.message));
    }, answer ? 250 : 0);
    return () => {
      live = false;
      clearTimeout(t);
    };
  }, [scene, i]);
  const pick = (m) => {
    if (m && m.ptr) select(m.ptr);
    else select(null);
  };
  return html`<div class="map-3d" ref=${box}>
    ${answer ? html`<${Room3D} preview=${answer} room=${null} selected=${selected} onPick=${pick}
      onReady=${(h) => { if (box.current) box.current.room3d = h; }} />` : null}
    ${!answer ? html`<p class="map-wait">${error ? "The scene couldn't be drawn: " + error : "Drawing the scene..."}</p>` :
      null}
    <p class="map-3d-hint">Drag to turn it, right-drag to slide it, the wheel to zoom; click a thing to choose it</p>
  </div>`;
}

function KeyLine({ item, onPick, children }) {
  return html`<li><button type="button" class="map-line" onClick=${() => onPick(item.ptr)}>${children}</button></li>`;
}

// The scene's keys and what they open, so a maker sees every lock has its key
function KeysPanel({ plans, scene, ptr, selected }) {
  const k = useMemo(() => g.keysOf(plans, scene, ptr), [plans, scene, ptr]);
  const none = !k.small.length && !k.boss.length && !k.locked.length && !k.bossDoors.length;
  const where = (it) => `${it.what === "chest" ? "a chest" : "on the floor"} in ${it.room}`;
  const door = (d) => `the ${d.kind === "boss" ? "boss door" : d.kind} from ${d.rooms[0]} to ${d.rooms[1]}`;
  const pick = (p) => select(p);
  return html`<section class="map-panel map-keys" data-keys aria-label="keys">
    <h3><${Icon} name="link" size=${13} /> Keys</h3>
    ${none ? html`<p class="map-quiet">No keys or locked doors here. A door locked by a small key needs one: in a
      chest (GI_KEY_SMALL) or on the floor (a small key pickup).</p>` : null}
    ${k.small.length || k.locked.length ? html`<div class="map-keyset" data-keyset="small">
      <h4>Small keys <span class="map-count">${k.small.length}</span></h4>
      <ul>${k.small.map((it) => html`<${KeyLine} key=${it.ptr} item=${it} onPick=${pick}>
        <span class="map-key-dot small" />${where(it)}<//>`)}
        ${!k.small.length ? html`<li class="map-quiet">none</li>` : null}</ul>
      <h4>Doors they open <span class="map-count">${k.locked.length}</span></h4>
      <ul>${k.locked.map((d) => html`<${KeyLine} key=${d.ptr} item=${d} onPick=${pick}>
        <span class="map-lock-dot" />${door(d)}<small>switch flag ${d.flag} keeps it open</small><//>`)}
        ${!k.locked.length ? html`<li class="map-quiet">none</li>` : null}</ul>
    </div>` : null}
    ${k.boss.length || k.bossDoors.length ? html`<div class="map-keyset" data-keyset="boss">
      <h4>The boss key <span class="map-count">${k.boss.length}</span></h4>
      <ul>${k.boss.map((it) => html`<${KeyLine} key=${it.ptr} item=${it} onPick=${pick}>
        <span class="map-key-dot boss" />${where(it)}<//>`)}
        ${!k.boss.length ? html`<li class="map-quiet">none</li>` : null}</ul>
      <h4>The boss door <span class="map-count">${k.bossDoors.length}</span></h4>
      <ul>${k.bossDoors.map((d) => html`<${KeyLine} key=${d.ptr} item=${d} onPick=${pick}>
        <span class="map-lock-dot boss" />${door(d)}<//>`)}
        ${!k.bossDoors.length ? html`<li class="map-quiet">none</li>` : null}</ul>
    </div>` : null}
    ${k.notes.length ? html`<ul class="map-notes">${k.notes.map((n, j) => html`<li key=${j} class=${n.level}
      data-note=${n.level}><${Icon} name=${n.level === "ok" ? "ok" : "warn"} size=${13} /><span>${n.text}</span>
      </li>`)}</ul>` : null}
  </section>`;
}

function WaysPanel({ ways, ptr, selected }) {
  return html`<section class="map-panel" aria-label="ways">
    <h3>Ways between rooms <span class="map-count">${ways.length}</span></h3>
    ${ways.length ? html`<ul>${ways.map((w) => {
      const p = join(ptr, "doors", w.k);
      const lock = lockOf(w.kind, w.lock);
      return html`<li key=${p}><button type="button" class=${"map-line" + (selected === p ? " on" : "")}
        onClick=${() => select(p)} data-way-line=${w.k}>
        <span class="map-swatch" style=${`background:${WAY_COLOURS[w.kind] || "#888"}`} />
        <span>${(WAY_WORDS[w.kind] || w.kind)}: ${w.a ? w.a.name : "?"} to ${w.b ? w.b.name : "?"}</span>
        ${lock ? html`<small>${lock.words}</small>` : null}
        ${!w.ok ? html`<small class="bad">${w.why}</small>` : null}</button></li>`;
    })}</ul>` : html`<p class="map-quiet">No ways yet. Rooms that touch need one: choose "Add a way", then the two
      rooms.</p>`}
  </section>`;
}

function SpawnsPanel({ spawns, plans, ptr, selected }) {
  const exits = useMemo(() => plans.flatMap((p) => g.contentsOf(p, ptr).filter((m) => m.type === "exit")
    .map((m) => ({ ...m, room: p.name }))), [plans, ptr]);
  return html`<section class="map-panel" aria-label="spawns and exits">
    <h3>Where Link comes in <span class="map-count">${spawns.length}</span></h3>
    <ul>${spawns.map((s) => html`<li key=${s.ptr}><button type="button" class=${"map-line" + (selected === s.ptr ?
      " on" : "")} onClick=${() => select(s.ptr)} data-spawn-line=${s.k}><span class="map-spawn-chip">${s.k}</span>
      <span>${s.room ? s.room.name : "?"}${s.cell ? ` (${s.cell[0]}, ${s.cell[1]})` : ""}</span>
      ${s.name ? html`<small>${s.name}</small>` : null}</button></li>`)}</ul>
    <h3>Ways out <span class="map-count">${exits.length}</span></h3>
    ${exits.length ? html`<ul>${exits.map((m) => html`<li key=${m.ptr}><button type="button" class="map-line"
      onClick=${() => select(m.ptr)}><span class="map-exit-chip" /><span>${m.room}: ${g.exitWords(m.to)}</span>
      </button></li>`)}</ul>` : html`<p class="map-quiet">None: an exit pad is a room's "exits" or a cell whose
      letter has an "exit".</p>`}
  </section>`;
}

// The check's problems in the scene, each going to its thing on the map
function SceneProblems({ ptr, list }) {
  if (!list.length) return null;
  return html`<ul class="map-problems" aria-label="the scene's problems">${list.slice(0, 12).map((d, j) => html`
    <li key=${j} class=${d.level}><button type="button" onClick=${() => {
      navigate(ptr, { focus: d.path, replace: true });
    }}><${Icon} name=${d.level === "error" ? "error" : "warn"} size=${13} /><span>${d.message}</span></button></li>`)}
    ${list.length > 12 ? html`<li class="map-quiet">and ${list.length - 12} more in Problems, below</li>` : null}
  </ul>`;
}

// The thing a problem's pointer names on the map: a way, a spawn, a thing or piece, or a room
export function markerOf(ptr, path) {
  const rest = path.slice(ptr.length);
  const m = /^\/(doors|spawns)\/(\d+)/.exec(rest) || /^\/rooms\/\d+\/(put|pieces|exits)\/\d+/.exec(rest) ||
    /^\/rooms\/\d+/.exec(rest);
  return m ? ptr + m[0] : null;
}

export function SceneView({ ptr }) {
  const i = +ptr.split("/")[2];
  const scene = useProject((p) => get(p, ptr));
  const selected = useSelection();
  const route = useRouteState();
  const [mode, setMode] = useState("map");
  const [tool, setTool] = useState("select");
  const [wayFrom, setWayFrom] = useState(null);
  const [more, setMore] = useState(false);
  const problems = useProblems(ptr);
  const plans = useMemo(() => g.plansOf(scene), [scene]);
  const ways = useMemo(() => g.placeWays(plans, scene), [plans, scene]);
  const spawns = useMemo(() => g.spawnsOf(plans, scene, ptr), [plans, scene, ptr]);
  const handle = useRef(null);
  const byMarker = useMemo(() => {
    const out = new Map();
    for (const d of problems) {
      const m = markerOf(ptr, d.path || "");
      if (!m) continue;
      if (!out.has(m)) out.set(m, []);
      out.get(m).push(d);
    }
    return out;
  }, [problems, ptr]);

  // A problem's click (the route's focus in this scene): its thing chosen on the map
  useEffect(() => {
    if (route.ptr !== ptr || !route.focus || !under(route.focus, ptr)) return;
    const m = markerOf(ptr, route.focus);
    if (m) select(m);
  }, [route.seq]);

  useEffect(() => {  // (another scene: the tools put down)
    setTool("select");
    setWayFrom(null);
  }, [ptr]);

  if (!scene || typeof scene !== "object") return html`<div data-ptr=${ptr}>This scene can't be read.</div>`;
  const roomSel = selected && new RegExp(`^${ptr}/rooms/(\\d+)`).exec(selected);
  const chosenRoom = roomSel ? +roomSel[1] : null;

  const useTool = (t) => {
    setTool(tool === t ? "select" : t);
    setWayFrom(t === "way" && chosenRoom !== null && tool !== "way" ? chosenRoom : null);
  };
  const roomPick = (index) => {
    if (wayFrom === null || wayFrom === index) {
      setWayFrom(index);
      return;
    }
    const made = act.addWay(i, wayFrom, index);
    if (made) {
      setTool("select");
      setWayFrom(null);
      select(made);
    }
  };
  const addRoom = () => {
    const made = act.addRoomBeside(i, chosenRoom);
    if (made) select(made);
  };
  const onDelete = (p) => {
    const m = /\/(doors|spawns)\/(\d+)$/.exec(p);
    if (m && m[1] === "doors") act.deleteWay(i, +m[2]);
    else if (m) act.deleteSpawn(i, +m[2]);
  };
  const hint = tool === "way" ? (wayFrom === null ? "Click the first of two rooms that touch." :
    `Now click a room beside ${plans[wayFrom] ? plans[wayFrom].name : "it"} (lit): the way goes on their shared wall.`) :
    tool === "spawn" ? "Click where Link comes in." :
    "Drag a room to move it, a way along its wall, a spawn to another cell. Double-click a room to open it.";
  return html`<div class="map-view" data-ptr=${ptr}>
    <${SceneSettings} ptr=${ptr} scene=${scene} />
    <div class="map-bar">
      <${Tabs} tabs=${[{ id: "map", label: "Map" }, { id: "3d", label: "3D" }]} value=${mode} onChange=${setMode} />
      <span class="map-bar-sep" />
      <${Button} small icon="plus" onClick=${addRoom} id="map-add-room"
        title=${chosenRoom !== null ? "A new room of 4 by 4 cells beside the chosen room, joined to it by a door" :
          "A new room of 4 by 4 cells beside the last room (choose a room first to put it beside that one)"}>
        Add a room<//>
      <${Button} small icon="plus" onClick=${() => useTool("way")} id="map-add-way" disabled=${mode !== "map"}
        class=${tool === "way" ? "map-tool-on" : ""} title="A way between two rooms that touch">Add a way<//>
      <${Button} small icon="plus" onClick=${() => useTool("spawn")} id="map-add-spawn" disabled=${mode !== "map"}
        class=${tool === "spawn" ? "map-tool-on" : ""} title="A new spawn: where Link comes in">Add a spawn<//>
      <span class=${"map-hint" + (tool !== "select" ? " tool" : "")}>${mode === "map" ? hint : ""}</span>
      ${tool !== "select" ? html`<${Button} small onClick=${() => { setTool("select"); setWayFrom(null); }}>
        Cancel<//>` : null}
      ${mode === "map" ? html`<${Button} small onClick=${() => handle.current && handle.current.fit()}
        title="Fit the scene in the view (F)">Fit<//>` : null}
    </div>
    <div class="map-main">
      <div class="map-stage">
        ${mode === "map" ? html`<${MapPlan} scene=${scene} scenePtr=${ptr} selected=${selected} tool=${tool}
          wayFrom=${wayFrom} problems=${(p) => byMarker.get(p) || null}
          onReady=${(h) => { handle.current = h; }}
          onSelect=${(p) => select(p)} onOpenRoom=${(index) => act.openRoom(i, index)}
          onMoveRoom=${(index, dx, dz) => act.moveRoom(i, index, dx, dz)}
          onMoveSpawn=${(k, plan, x, z) => act.moveSpawn(i, k, plan, x, z)}
          onMoveWay=${(k, at) => act.setWay(i, k, { at }, "move the way")}
          onRoomPick=${roomPick} onAddSpawn=${(plan, x, z) => {
            const made = act.addSpawn(i, plan, x, z);
            setTool("select");
            select(made);
          }} onDelete=${onDelete} onEscape=${() => {
            if (tool !== "select") {
              setTool("select");
              setWayFrom(null);
            } else select(null);
          }} />` : html`<${Scene3D} i=${i} selected=${selected} />`}
      </div>
      <aside class="map-side">
        <${KeysPanel} plans=${plans} scene=${scene} ptr=${ptr} selected=${selected} />
        <${WaysPanel} ways=${ways} ptr=${ptr} selected=${selected} />
        <${SpawnsPanel} spawns=${spawns} plans=${plans} ptr=${ptr} selected=${selected} />
      </aside>
    </div>
    <${SceneProblems} ptr=${ptr} list=${problems} />
    <div class="map-more">
      <button type="button" class="map-more-toggle" aria-expanded=${more} onClick=${() => setMore(!more)}>
        <${Icon} name="right" size=${12} /> All of the scene's fields</button>
      ${more ? html`<${SchemaForm} ptr=${ptr} />` : null}
    </div>
  </div>`;
}
