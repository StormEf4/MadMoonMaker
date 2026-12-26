// The Places view (DESIGN.md, Round 2, "map"): what a project puts in the game's own rooms (maker/README.md, "The
// game's rooms"; makerkit/parts/places.py). The list of them, and one place: what it is (a door into the project,
// something put in, something left out, an exit sent elsewhere, grotto holes), the game's scene by its name
// (gameroom.scenes, searchable) and its room, the room from above read from the maker's own ROM (GameRoomPicker:
// a click on a floor puts it there, a drag from its mark turns it), the project's other places in that room as marks,
// and where a door leads (the project's scenes and their spawns) and whether it's the way back out.
import { html, useEffect, useMemo, useRef, useState } from "../lib/html.js";
import { get, join } from "../lib/pointer.js";
import { askForCopy } from "../app/copies.js";
import { skippedKept, useRom } from "../app/rom.js";
import { useProblems } from "../checks.js";
import { NumberInput, PICKERS, Row, SchemaForm, Select } from "../forms/index.js";
import { ProblemList } from "../forms/inputs.js";
import { kit } from "../kit.js";
import { lists } from "../manifest.js";
import { navigate } from "../nav.js";
import { GameRoomPicker, floorAt } from "../places/picker.js";
import { store, useProject } from "../store.js";
import { Button, Icon } from "../ui/index.js";
import { addPlace } from "../app/outline.js";

export const WHAT = {
  door: ["A door into your project", "A door in the game's room that leads into one of your scenes"],
  add: ["Something put in", "One of the things a room of yours can have, put in the game's room"],
  skip: ["Something left out", "One of the game's own things in that room, left out"],
  exit: ["An exit sent elsewhere", "One of the scene's own exits, leading somewhere else instead"],
  grotto: ["Grotto holes", "The scene's grotto holes, leading somewhere else instead"],
};
const PUT_KINDS = ["thing", "prop", "chest", "pot", "crate", "pickup", "enemy", "person", "sign", "torch", "switch", "block",
                   "event", "actor"];

// The game's scenes a place can go in (gameroom.scenes: no ROM needed), asked once
let scenesAsked = null;
export function useGameScenes() {
  const [list, setList] = useState(null);
  useEffect(() => {
    if (!scenesAsked) scenesAsked = kit.ready.then(() => kit.call("gameroom.scenes")).then((a) => a.scenes);
    let live = true;
    scenesAsked.then((s) => live && setList(s), () => { scenesAsked = null; });
    return () => { live = false; };
  }, []);
  return list;
}
export const sceneWords = (scenes, id) => {
  const s = scenes && scenes.find((x) => x.scene === id);
  return s ? s.name : typeof id === "string" ? id.replace(/^SCENE_/, "").toLowerCase().replace(/_/g, " ") : "?";
};

// A room of the game's, read from the maker's ROM in the worker (gameroom.room), each asked once a ROM
const rooms = new Map();
export function useGameRoom(scene, room, romState, sha1) {
  const [answer, setAnswer] = useState({ room: null, error: null, key: null });
  const key = `${sha1}|${scene}|${room}`;
  useEffect(() => {
    if (romState !== "ok" || typeof scene !== "string" || !Number.isInteger(room) || room < 0) return undefined;
    if (!rooms.has(key)) {
      rooms.set(key, kit.call("gameroom.room", scene, room).catch((e) => {
        rooms.delete(key);
        throw e;
      }));
    }
    let live = true;
    rooms.get(key).then((r) => live && setAnswer({ room: r, error: null, key }),
                        (e) => live && setAnswer({ room: null, error: e.message, key }));
    return () => { live = false; };
  }, [key, romState]);
  return answer.key === key ? answer : { room: null, error: null, key: null };
}

// The game's scene, by its name: a button that opens a search of them all
export function ScenePicker({ value, scenes, onChange }) {
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const box = useRef(null);
  useEffect(() => {
    if (!open) return undefined;
    const away = (e) => box.current && !box.current.contains(e.target) && setOpen(false);
    document.addEventListener("pointerdown", away);
    return () => document.removeEventListener("pointerdown", away);
  }, [open]);
  const words = q.trim().toLowerCase();
  const found = (scenes || []).filter((s) => !words || s.name.toLowerCase().includes(words) ||
    s.scene.toLowerCase().includes(words)).sort((a, b) => a.name.localeCompare(b.name));
  const pick = (s) => {
    setOpen(false);
    setQ("");
    onChange(s.scene);
  };
  return html`<div class="map-scene-pick" ref=${box}>
    <button type="button" class="in map-scene-button" aria-expanded=${open} onClick=${() => setOpen(!open)}
      title=${value || ""}>${sceneWords(scenes, value)}<${Icon} name="down" size=${12} /></button>
    ${open ? html`<div class="map-scene-pop">
      <input class="in" placeholder="Search the game's places" value=${q} aria-label="search the game's places"
        ref=${(el) => el && !el.dataset.focused && (el.dataset.focused = "1", el.focus())}
        onInput=${(e) => setQ(e.currentTarget.value)}
        onKeyDown=${(e) => {
          if (e.key === "Enter" && found.length) pick(found[0]);
          if (e.key === "Escape") setOpen(false);
        }} />
      <ul class="list">${found.map((s) => html`<li key=${s.scene} data-scene=${s.scene}
        class=${s.scene === value ? "on" : ""} onClick=${() => pick(s)}><span class="list-label">${s.name}</span>
        <span class="list-note">${s.rooms === 1 ? "1 room" : s.rooms + " rooms"}</span></li>`)}
        ${!found.length ? html`<li class="map-quiet">None by that name</li>` : null}</ul>
    </div>` : null}
  </div>`;
}

// A place's spot and facing, wherever its kind keeps them
const spotOf = (pl) => (pl.what === "add" ? { pos: (pl.put || {}).pos, yaw: (pl.put || {}).yaw || 0 } :
  { pos: pl.pos, yaw: pl.yaw || 0 });
const hasSpot = (what) => what === "door" || what === "add" || what === "skip";

// A place made another kind, keeping what it can
function reshape(pl, what, project) {
  const pos = Array.isArray(pl.pos) ? pl.pos : pl.put && Array.isArray(pl.put.pos) ? pl.put.pos : [0, 0, 0];
  const yaw = typeof pl.yaw === "number" ? pl.yaw : pl.put && typeof pl.put.yaw === "number" ? pl.put.yaw : 0;
  const first = ((project && project.scenes) || []).find((s) => s && typeof s.name === "string");
  const to = pl.to !== undefined ? pl.to : first ? { scene: first.name, spawn: 0 } : "back";
  const room = Number.isInteger(pl.room) && pl.room >= 0 ? pl.room : 0;
  const when = pl.when ? { when: pl.when } : {};
  if (what === "door") return { what, scene: pl.scene, room, pos, yaw, to, way_back: pl.way_back !== false, ...when };
  if (what === "add") return { what, scene: pl.scene, room, put: pl.put || { kind: "thing", pos, yaw }, ...when };
  if (what === "skip") return { what, scene: pl.scene, room, actor: pl.actor || "", pos, ...when };
  if (what === "exit") return { what, scene: pl.scene, exit: Number.isInteger(pl.exit) ? pl.exit : 0, to, ...when };
  return { what, scene: pl.scene, room: -1, to, ...when };
}

// Where a door leads: a scene of the project's and its spawn
function LeadsTo({ ptr, value, problems }) {
  const scenes = useProject((p) => p && p.scenes) || [];
  const names = scenes.map((s) => s && s.name).filter((n) => typeof n === "string");
  const to = value && typeof value === "object" && typeof value.scene === "string" ? value : null;
  const sc = to ? scenes.find((s) => s && s.name === to.scene) : null;
  const spawns = sc && Array.isArray(sc.spawns) ? sc.spawns : [];
  const set = (v) => store.set(ptr, v, "change where it leads");
  return html`<${Row} ptr=${ptr} label="Leads to" problems=${problems}
      help="The scene of yours Link goes into, and the spawn he comes in at">
    ${to || value === undefined ? html`<div class="pick">
      <${Select} options=${names} value=${to ? to.scene : undefined} blank="(choose a scene)" label="scene"
        onChange=${(n) => set({ scene: n, spawn: 0 })} />
      ${to ? html`<${Select} label="spawn" options=${spawns.map((_, k) => k)} value=${to.spawn === undefined ? 0 :
        to.spawn} labels=${spawns.map((s, k) => `spawn ${k}${s && s.room !== undefined ? ", in " + s.room : ""}` +
        `${s && s.name ? " (" + s.name + ")" : ""}`)} onChange=${(k) => set({ scene: to.scene, spawn: k })} />
        <${Button} small icon="link" title="Show the spawn on the scene's map" onClick=${() => {
          const i = scenes.indexOf(sc);
          if (i >= 0) navigate(`/scenes/${i}`);
        }} />` : null}
    </div>` : html`<${PICKERS.entrance} value=${value} onChange=${set} />`}
  <//>`;
}

export function RomNeeded({ state }) {
  return html`<div class="map-rom-needed">
    <p><b>The game's rooms are read from your own ROM.</b> Choose it to see this room from above and click where the
      place goes. It stays in this browser: nothing is uploaded.</p>
    <${Button} kind="primary" icon="chip" disabled=${state === "checking"} onClick=${askForCopy}>${state ===
      "checking" ? "Checking the ROM..." : state === "bad" ? "Not that ROM: choose again" : skippedKept() ?
      "Use the ROM kept here" : "Choose your ROM"}<//>
  </div>`;
}

export function PlaceView({ ptr }) {
  const n = +ptr.split("/")[2];
  const place = useProject((p) => get(p, ptr));
  const all = useProject((p) => p && p.places) || [];
  const project = useProject();
  const scenes = useGameScenes();
  const rom = useRom();
  const problems = useProblems(ptr);
  const [more, setMore] = useState(false);
  const pl = place && typeof place === "object" ? place : {};
  const what = pl.what in WHAT ? pl.what : "door";
  const roomNo = Number.isInteger(pl.room) ? pl.room : what === "exit" || what === "grotto" ? -1 : 0;
  const shown = roomNo >= 0 ? roomNo : 0;
  const game = useGameRoom(hasSpot(what) ? pl.scene : null, shown, rom.state, rom.sha1);
  const info = scenes && scenes.find((s) => s.scene === pl.scene);
  const at = (key) => problems.filter((d) => d.path === join(ptr, key) || (d.path || "").startsWith(join(ptr, key) +
    "/"));
  const spot = spotOf(pl);
  const others = useMemo(() => all.map((o, k) => ({ o, k })).filter(({ o, k }) => k !== n && o && o.scene ===
    pl.scene && (Number.isInteger(o.room) ? o.room : 0) === shown && hasSpot(o.what)).map(({ o, k }) => {
    const s = spotOf(o);
    return s.pos ? { pos: s.pos, yaw: o.what === "skip" ? null : s.yaw, name: `Place ${k + 1}: ` +
      (WHAT[o.what] || [o.what])[0].toLowerCase() } : null;
  }).filter(Boolean), [all, n, pl.scene, shown]);
  const onFloor = game.room && spot.pos ? floorAt(game.room, spot.pos[0], spot.pos[2], spot.pos[1] + 2) : null;
  const off = game.room && spot.pos && (!onFloor || Math.abs(onFloor.y - spot.pos[1]) > 2);

  const put = ({ pos, yaw }) => {
    if (what === "add") store.set(ptr, { ...pl, put: { ...(pl.put || { kind: "thing" }), pos, yaw } }, "put it there");
    else if (what === "skip") store.set(ptr, { ...pl, pos }, "put it there");
    else store.set(ptr, { ...pl, pos, yaw }, pos === spot.pos ? "turn it" : "put it there");
  };
  const setScene = (scene) => store.set(ptr, { ...pl, scene, ...(hasSpot(what) ? { room: 0 } : {}) },
                                        "choose the game's scene");
  return html`<div class="map-places" data-ptr=${ptr} data-place=${n}>
    <div class="map-whats" role="radiogroup" aria-label="what it is">${Object.entries(WHAT).map(([w, [label, help]]) =>
      html`<button type="button" key=${w} role="radio" aria-checked=${w === what} data-what=${w} title=${help}
        class=${"map-kind" + (w === what ? " on" : "")}
        onClick=${() => w !== what && store.set(ptr, reshape(pl, w, project), "make it " + label.toLowerCase())}>
        ${label}</button>`)}</div>
    <p class="map-insp-help">${WHAT[what][1]}.</p>
    <div class="map-place-grid">
      <div class="map-place-fields">
        <${Row} ptr=${join(ptr, "scene")} label="The game's place" problems=${at("scene")}
            help=${info ? `${info.scene}: ${info.rooms === 1 ? "1 room" : info.rooms + " rooms"}` : "Its scene"}>
          <${ScenePicker} value=${pl.scene} scenes=${scenes} onChange=${setScene} />
        <//>
        ${what !== "exit" ? html`<${Row} ptr=${join(ptr, "room")} label="Room" problems=${at("room")}
            help=${what === "grotto" ? "Every room of the scene, or one" : "Which of its rooms"}>
          <${Select} label="room" options=${[...(what === "grotto" || what === "add" ? [-1] : []),
            ...Array.from({ length: info ? info.rooms : Math.max(1, roomNo + 1) }, (_, k) => k)]}
            labels=${[...(what === "grotto" || what === "add" ? ["Every room"] : []),
              ...Array.from({ length: info ? info.rooms : Math.max(1, roomNo + 1) }, (_, k) => `Room ${k}`)]}
            value=${roomNo} onChange=${(r) => store.set(join(ptr, "room"), r, "choose the room")} />
        <//>` : null}
        ${what === "door" || what === "exit" || what === "grotto" ? html`<${LeadsTo} ptr=${join(ptr, "to")}
          value=${pl.to} problems=${at("to")} />` : null}
        ${what === "door" ? html`<${Row} ptr=${join(ptr, "way_back")} label="Way back" problems=${at("way_back")}
            help="An exit of yours that leads back out brings Link out of this door">
          <label class="check"><input type="checkbox" checked=${pl.way_back !== false} aria-label="the way back out"
            onChange=${(e) => store.set(join(ptr, "way_back"), e.currentTarget.checked, "change the way back")} />
            <span>${pl.way_back !== false ? "Link comes back out here" : "not the way back"}</span></label>
        <//>` : null}
        ${what === "exit" ? html`<${Row} ptr=${join(ptr, "exit")} label="The exit" problems=${at("exit")}
            help="The scene's own exit, by its number in the scene's list">
          <${NumberInput} value=${pl.exit} label="the exit" s=${{ type: "integer", minimum: 0 }}
            onChange=${(e) => store.set(join(ptr, "exit"), e, "choose the exit")} />
        <//>` : null}
        ${what === "skip" ? html`<${Row} ptr=${join(ptr, "actor")} label="Leave out" problems=${at("actor")}
            help="One of the room's own (its name and spot from the room); or type an actor's name">
          ${game.room && game.room.actors && game.room.actors.length ? html`<${Select} label="the room's own"
            options=${game.room.actors.map((a, k) => k)} blank="(choose one of the room's)"
            value=${game.room.actors.findIndex((a) => a.actor === pl.actor && pl.pos && Math.abs(a.pos[0] -
              pl.pos[0]) < 2 && Math.abs(a.pos[2] - pl.pos[2]) < 2)}
            labels=${game.room.actors.map((a) => `${a.actor.replace(/^ACTOR_/, "")} at ${Math.round(a.pos[0])}, ` +
              `${Math.round(a.pos[2])}`)}
            onChange=${(k) => { const a = game.room.actors[k]; store.set(ptr, { ...pl, actor: a.actor,
              pos: a.pos.map(Math.round) }, "choose what's left out"); }} />` : null}
          <${PICKERS.actor} value=${pl.actor} onChange=${(a) => store.set(join(ptr, "actor"), a, "choose what's left out")} />
        <//>` : null}
        ${what === "add" ? html`<${Row} ptr=${join(ptr, "put")} label="What's put in" problems=${at("put")}
            help="Its kind; the rest of it below">
          <${Select} label="its kind" options=${PUT_KINDS} value=${(pl.put || {}).kind}
            onChange=${(k) => store.set(join(ptr, "put"), { kind: k, pos: spot.pos || [0, 0, 0], yaw: spot.yaw },
              "change what's put in")} />
        <//>` : null}
        ${hasSpot(what) ? html`<${Row} ptr=${join(ptr, what === "add" ? "put/pos" : "pos")} label="Where"
            problems=${at(what === "add" ? "put/pos" : "pos")} help="Click the room's floor on the right">
          <span class="map-pos-words">${spot.pos ? `x ${spot.pos[0]}, z ${spot.pos[2]}, on the floor at ` +
            `${spot.pos[1]}` : "not put yet"}${what !== "skip" ? `, facing ${spot.yaw}°` : ""}</span>
          ${off ? html`<span class="f-note warn">It isn't on a floor of this room: click the floor where it goes.
            </span>` : null}
        <//>` : null}
        <${ProblemList} list=${problems.filter((d) => d.path === ptr)} />
      </div>
      ${hasSpot(what) ? html`<div class="map-place-room" data-loaded=${game.room ? `${pl.scene}/${shown}` : ""}>
        ${rom.state !== "ok" ? html`<${RomNeeded} state=${rom.state} />` :
          game.error ? html`<p class="f-note bad">The room couldn't be read: ${game.error}</p>` :
          !game.room ? html`<p class="map-wait">Reading the room from your ROM...</p>` :
          html`<${GameRoomPicker} room=${game.room} value=${{ pos: spot.pos, yaw: spot.yaw }} others=${others}
            onChange=${put} />`}
      </div>` : null}
    </div>
    ${what === "add" && pl.put ? html`<div class="map-more open"><h4 class="map-insp-h">What's put in</h4>
      <${SchemaForm} ptr=${join(ptr, "put")} /></div>` : null}
    <div class="map-more">
      <button type="button" class="map-more-toggle" aria-expanded=${more} onClick=${() => setMore(!more)}>
        <${Icon} name="right" size=${12} /> All of its fields (when it's there, and the rest)</button>
      ${more ? html`<${SchemaForm} ptr=${ptr} />` : null}
    </div>
  </div>`;
}

export function PlacesView({ ptr }) {
  const places = useProject((p) => p && p.places);
  const scenes = useGameScenes();
  const list = Array.isArray(places) ? places : [];
  const leads = (to) => (to === "back" ? "back out" : to && typeof to === "object" ? (to.scene ? `${to.scene}, spawn ` +
    `${to.spawn || 0}` : to.game ? to.game.toLowerCase().replace(/_/g, " ") : "") : "");
  return html`<div class="map-places-list" data-ptr=${ptr}>
    <p class="map-insp-help">Places are what your project changes in the game's own rooms: a door into your scenes,
      something put in or left out, an exit or grotto holes sent elsewhere. A player reaches your project through them.</p>
    <div class="map-insp-actions"><${Button} kind="primary" small icon="plus" id="map-add-place" onClick=${() => {
      const made = addPlace();
      if (made) navigate(made);
    }}>Add a place<//></div>
    ${list.length ? html`<ul class="map-place-rows">${list.map((pl, k) => {
      const o = pl && typeof pl === "object" ? pl : {};
      return html`<li key=${k}><button type="button" class="map-line" data-place-row=${k}
        onClick=${() => navigate(`/places/${k}`)}><span class="map-place-what">${(WHAT[o.what] || [o.what || "?"])[0]}</span>
        <span>${sceneWords(scenes, o.scene)}${Number.isInteger(o.room) && o.room >= 0 ? ", room " + o.room : ""}</span>
        ${o.to !== undefined ? html`<small>to ${leads(o.to)}</small>` : null}</button></li>`;
    })}</ul>` : html`<p class="map-quiet">None yet: add a door so a player can get into your project.</p>`}
  </div>`;
}
