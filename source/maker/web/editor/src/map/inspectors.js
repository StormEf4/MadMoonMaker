// The map's inspectors: a way (its kind, its two rooms, where it is on their wall, its lock in plain words), a spawn
// (its room and cell, the way Link faces, how he comes in, who comes in by it) and a room chosen on the map (what it
// is, its ways, the rooms it meets and a way to each). Each keeps the schema form one click away.
import { html, useMemo, useState } from "../lib/html.js";
import { get, join } from "../lib/pointer.js";
import { useProblems } from "../checks.js";
import { NumberInput, PICKERS, Row, SchemaForm, Select, TextInput } from "../forms/index.js";
import { ProblemList } from "../forms/inputs.js";
import { select } from "../nav.js";
import { store, useProject } from "../store.js";
import { Button, Icon } from "../ui/index.js";
import * as act from "./actions.js";
import * as g from "./geometry.js";
import { WAY_COLOURS, WAY_WORDS, lockOf } from "./plan.js";

const WAY_HELP = {
  door: "A wooden door, opened with A (60 wide, 100 tall)",
  shutter: "A dungeon's sliding door: it opens as Link walks up (80 wide, 110 tall)",
  boss: "The boss's door: always locked by the boss key, opened only from the room it faces (120 wide, 160 tall)",
  hall: "A dark loading hall: the next room is loaded as Link walks into the black",
  opening: "An open doorway with no door",
};
const LOCKS = {
  door: ["none", "key"],
  shutter: ["none", "clear", "switch", "key"],
  boss: ["key"],
  hall: ["none"],
  opening: ["none"],
};
const LOCK_WORDS = { none: "Not locked", clear: "Shut until the room it faces is cleared of enemies",
                     switch: "Shut until a switch flag is set", key: "Locked by a small key" };

const lockMode = (lock) => (lock === "clear" ? "clear" : lock && typeof lock === "object" ? ("key" in lock ? "key" :
  "switch" in lock ? "switch" : "none") : "none");

function More({ ptr, label = "All of its fields" }) {
  const [open, setOpen] = useState(false);
  return html`<div class="map-more">
    <button type="button" class="map-more-toggle" aria-expanded=${open} onClick=${() => setOpen(!open)}>
      <${Icon} name="right" size=${12} /> ${label}</button>
    ${open ? html`<${SchemaForm} ptr=${ptr} />` : null}
  </div>`;
}

// The problems at a field of a value (its pointer and under it), from the value's whole list
const at = (all, ptr) => all.filter((d) => d.path === ptr || (d.path || "").startsWith(ptr + "/"));

const parse = (ptr, what) => {
  const m = new RegExp(`^/scenes/(\\d+)/${what}/(\\d+)$`).exec(ptr);
  return m ? [+m[1], +m[2]] : [0, 0];
};

export function WayInspector({ ptr, value }) {
  const [i, k] = parse(ptr, "doors");
  const scene = useProject((p) => get(p, `/scenes/${i}`)) || {};
  const plans = useMemo(() => g.plansOf(scene), [scene]);
  const w = useMemo(() => g.placeWay(plans, value, k), [plans, value, k]);
  const problems = useProblems(ptr);
  const way = value && typeof value === "object" ? value : {};
  const kind = way.kind || "door";
  const names = plans.filter(Boolean).map((p) => p.name);
  const rooms = Array.isArray(way.rooms) ? way.rooms : [];
  const mode = lockMode(way.lock);
  const set = (patch, label) => act.setWay(i, k, patch, label);
  const setKind = (next) => {
    if (next === kind) return;
    const patch = { kind: next };
    const allowed = LOCKS[next];
    if (next === "boss") patch.lock = mode === "key" ? way.lock : { key: g.freeFlag(g.usedSwitchFlags(scene)) };
    else if (!allowed.includes(mode)) patch.lock = undefined;
    if (g.DOORWAYS[next]) {
      patch.wide = undefined;
      patch.tall = undefined;
    }
    set(patch, `make it ${WAY_WORDS[next].toLowerCase()}`);
  };
  const setLock = (m) => {
    const used = g.usedSwitchFlags(scene);
    const own = way.lock && typeof way.lock === "object" ? (way.lock.key ?? way.lock.switch) : undefined;
    const n = typeof own === "number" ? own : g.freeFlag(used);
    set({ lock: m === "none" ? undefined : m === "clear" ? "clear" : { [m]: n } }, "change its lock");
  };
  const wall = w.axis === undefined ? null : w.axis === 0 ?
    `the wall at x ${Math.round(w.plane)}, from z ${Math.round(w.lo)} to ${Math.round(w.hi)}` :
    `the wall at z ${Math.round(w.plane)}, from x ${Math.round(w.lo)} to ${Math.round(w.hi)}`;
  const middle = way.at === undefined || way.at === null;
  const lockWords = lockOf(kind, way.lock);
  return html`<div class="map-insp" data-ptr=${ptr} data-way-inspector=${k}>
    <div class="map-kinds" role="radiogroup" aria-label="what kind of way">${g.WAY_KINDS.map((kd) => html`<button
      type="button" key=${kd} role="radio" aria-checked=${kd === kind} class=${"map-kind" + (kd === kind ? " on" : "")}
      data-kind=${kd} title=${WAY_HELP[kd]} onClick=${() => setKind(kd)}><span class="map-swatch"
      style=${`background:${WAY_COLOURS[kd]}`} />${WAY_WORDS[kd].replace(/^(A|An|The) /, "")}</button>`)}</div>
    <p class="map-insp-help">${WAY_HELP[kind] || ""}</p>
    <${Row} ptr=${join(ptr, "rooms")} label="Rooms" problems=${at(problems, join(ptr, "rooms"))}
        help="It stands between the room behind it and the room it faces">
      <div class="map-rooms-pick">
        <label><span>behind it</span><${Select} options=${names} value=${rooms[0]} label="the room behind it"
          onChange=${(n) => set({ rooms: [n, rooms[1]] }, "change its rooms")} /></label>
        <${Button} small title="The other way round" onClick=${() => set({ rooms: [rooms[1], rooms[0]] },
          "turn it round")}>⇄<//>
        <label><span>it faces</span><${Select} options=${names} value=${rooms[1]} label="the room it faces"
          onChange=${(n) => set({ rooms: [rooms[0], n] }, "change its rooms")} /></label>
      </div>
    <//>
    <${Row} ptr=${join(ptr, "at")} label="Where" problems=${at(problems, join(ptr, "at"))}
        help=${wall ? "On " + wall + ". Drag it along the wall on the map" : w.why}>
      <div class="map-where">
        <label class="check"><input type="checkbox" checked=${middle} aria-label="in the middle of the wall"
          onChange=${(e) => set({ at: e.currentTarget.checked ? undefined : (w.axis === 0 ? [Math.round(w.plane),
            Math.round(w.u)] : [Math.round(w.u), Math.round(w.plane)]) }, "move the way")} /><span>in the middle of
          their shared wall</span></label>
        ${!middle ? html`<span class="map-where-words">at</span>` : null}
        ${!middle && w.axis !== undefined ? html`<${NumberInput} small value=${Math.round(w.u)} label="along the wall"
          s=${{ type: "integer" }} onChange=${(u) => set({ at: w.axis === 0 ? [Math.round(w.plane), u] :
            [u, Math.round(w.plane)] }, "move the way")} /><span class="map-where-words">${(w.axis === 0 ? "z" : "x") +
          " along it"}</span>` : null}
      </div>
    <//>
    ${LOCKS[kind] && LOCKS[kind].length > 1 || kind === "boss" ? html`<${Row} ptr=${join(ptr, "lock")} label="Lock"
        problems=${at(problems, join(ptr, "lock"))} help=${lockWords ? lockWords.words : "Anyone can go through"}>
      <div class="pick">
        <${Select} options=${LOCKS[kind]} labels=${LOCKS[kind].map((m) => (kind === "boss" && m === "key" ?
          "Locked by the boss key" : LOCK_WORDS[m]))} value=${mode} label="its lock" onChange=${setLock} />
        ${mode === "switch" || mode === "key" ? html`<label class="ax"><span>${mode === "key" ?
          "kept open by switch flag" : "switch flag"}</span><${NumberInput} small label="switch flag"
          value=${way.lock[mode]} s=${{ type: "integer", minimum: 0, maximum: 127 }}
          onChange=${(n) => set({ lock: { [mode]: n } }, "change its lock")} /></label>` : null}
      </div>
    <//>` : null}
    ${kind === "hall" || kind === "opening" ? html`<${Row} ptr=${join(ptr, "wide")} label="Gap"
        problems=${at(problems, join(ptr, "wide")).concat(at(problems, join(ptr, "tall")))}
        help=${`Its gap: 40 to ${g.WAY_WIDE_MAX[kind]} wide, at least 100 tall`}>
      <div class="tuple">
        <label class="ax"><span>wide</span><${NumberInput} small value=${way.wide} label="wide"
          placeholder=${String(g.WAYS[kind][0])} s=${{ type: "integer", minimum: 40, maximum: g.WAY_WIDE_MAX[kind] }}
          onChange=${(n) => set({ wide: n }, "change its gap")} /></label>
        <label class="ax"><span>tall</span><${NumberInput} small value=${way.tall} label="tall"
          placeholder=${String(g.WAYS[kind][1])} s=${{ type: "integer", minimum: 100 }}
          onChange=${(n) => set({ tall: n }, "change its gap")} /></label>
      </div>
    <//>` : null}
    ${!w.ok && w.why && !problems.length ? html`<p class="f-note warn">${w.why}</p>` : null}
    <${ProblemList} list=${problems.filter((d) => d.path === ptr)} />
    <div class="map-insp-actions">
      <${Button} small icon="trash" onClick=${() => act.deleteWay(i, k)} id="map-delete-way">Delete this way<//>
    </div>
    <${More} ptr=${ptr} />
  </div>`;
}

const MODES = ["walk", "stand", "run"];
const MODE_WORDS = ["Walks in", "Stands there", "Runs in"];

export function SpawnInspector({ ptr, value }) {
  const [i, k] = parse(ptr, "spawns");
  const scene = useProject((p) => get(p, `/scenes/${i}`)) || {};
  const project = useProject();
  const plans = useMemo(() => g.plansOf(scene), [scene]);
  const problems = useProblems(ptr);
  const s = value && typeof value === "object" ? value : {};
  const names = plans.filter(Boolean).map((p) => p.name);
  const plan = g.planNamed(plans, s.room === undefined ? 0 : s.room);
  const refs = typeof scene.name === "string" ? g.entrancesTo(project, scene.name).filter((r) => r.spawn === k) : [];
  const Yaw = PICKERS.yaw;
  const moveTo = (n) => {
    const p = g.planNamed(plans, n);
    if (!p) return;
    act.moveSpawn(i, k, p, (p.x0 + p.x1) / 2, (p.z0 + p.z1) / 2);
  };
  return html`<div class="map-insp" data-ptr=${ptr} data-spawn-inspector=${k}>
    <p class="map-insp-help">Spawn ${k}: where Link comes in. ${refs.length ? `He comes in here by ${refs.map((r) =>
      r.what).join(", ")}.` : "Nothing leads here yet: a door of Places, an exit or the start can."}</p>
    <${Row} ptr=${join(ptr, "room")} label="Room" problems=${at(problems, join(ptr, "room"))}>
      <${Select} options=${names} value=${plan ? plan.name : s.room} label="its room" onChange=${moveTo} />
    <//>
    ${Array.isArray(s.cell) || (plan && !plan.boxed) ? html`<${Row} ptr=${join(ptr, "cell")} label="Cell"
        problems=${at(problems, join(ptr, "cell"))} help="Drag it on the map to another cell">
      <${PICKERS.cell} value=${s.cell} onChange=${(c) => store.set(join(ptr, "cell"), c, "move the spawn")} />
    <//>` : html`<${Row} ptr=${join(ptr, "pos")} label="Where" problems=${at(problems, join(ptr, "pos"))}
        help="Drag it on the map">
      <${PICKERS.pos} value=${s.pos} onChange=${(p) => store.set(join(ptr, "pos"), p, "move the spawn")} />
    <//>`}
    <${Row} ptr=${join(ptr, "yaw")} label="Facing" problems=${at(problems, join(ptr, "yaw"))}
        help="0 faces south (down the map), 90 east, 180 north, 270 west">
      <${Yaw} value=${s.yaw} onChange=${(y) => store.set(join(ptr, "yaw"), y, "turn the spawn")} />
    <//>
    <${Row} ptr=${join(ptr, "mode")} label="Comes in" problems=${at(problems, join(ptr, "mode"))}>
      <${Select} options=${MODES} labels=${MODE_WORDS} value=${s.mode === undefined ? "walk" : s.mode}
        label="how he comes in" onChange=${(m) => store.set(join(ptr, "mode"), m, "change how he comes in")} />
    <//>
    <${Row} ptr=${join(ptr, "name")} label="Name" problems=${at(problems, join(ptr, "name"))}
        help="Upper case, for the play test (it can have none)">
      <${TextInput} value=${s.name} pattern="^[A-Z][A-Z0-9_]*$" mono label="its name"
        onChange=${(t) => (t ? store.set(join(ptr, "name"), t.toUpperCase(), "name the spawn") :
          store.remove(join(ptr, "name"), "unname the spawn"))} />
    <//>
    <div class="map-insp-actions">
      <${Button} small icon="trash" onClick=${() => act.deleteSpawn(i, k)} id="map-delete-spawn">Delete this spawn<//>
    </div>
    <${More} ptr=${ptr} />
  </div>`;
}

export function RoomInspector({ ptr, value }) {
  const m = /^\/scenes\/(\d+)\/rooms\/(\d+)$/.exec(ptr);
  const i = +m[1], index = +m[2];
  const scene = useProject((p) => get(p, `/scenes/${i}`)) || {};
  const plans = useMemo(() => g.plansOf(scene), [scene]);
  const ways = useMemo(() => g.placeWays(plans, scene), [plans, scene]);
  const p = plans[index];
  const mine = ways.filter((w) => w.a === p || w.b === p);
  const meets = useMemo(() => (p ? g.meetings(plans).filter((x) => x.a === p || x.b === p)
    .map((x) => (x.a === p ? x.b : x.a)) : []), [plans, p]);
  if (!p) return html`<div class="map-insp" data-ptr=${ptr}><p class="f-note bad">This room can't be read: open it to
    mend it.</p><${Button} onClick=${() => act.openRoom(i, index)}>Open the room<//></div>`;
  const size = p.boxed ? `a box ${Math.round(p.x1 - p.x0)} by ${Math.round(p.z1 - p.z0)}` :
    `a grid of ${p.columns} by ${p.rows} cells, each ${p.cell} across`;
  const step = p.boxed ? 20 : p.cell;
  return html`<div class="map-insp" data-ptr=${ptr} data-room-inspector=${index}>
    <p class="map-insp-help">${`${p.name}: ${size}, its floor at ${Math.round(p.base)} and its walls ` +
      `${Math.round(p.top - p.base)} tall. Its corner is at x ${Math.round(p.x0)}, z ${Math.round(p.z0)}.`}</p>
    <div class="map-insp-actions">
      <${Button} kind="primary" small onClick=${() => act.openRoom(i, index)}>Open the room<//>
      <${Button} small icon="plus" onClick=${() => { const made = act.addRoomBeside(i, index); if (made) select(made); }}>
        Add a room beside it<//>
    </div>
    <div class="map-nudge" aria-label="move it a cell">
      <span>Move it a cell</span>
      ${[["\u2191", 0, -1, "north"], ["\u2193", 0, 1, "south"], ["\u2190", -1, 0, "west"], ["\u2192", 1, 0, "east"]]
        .map(([glyph, dx, dz, w]) => html`<${Button} small key=${w} title=${"Move it a cell " + w} data-nudge=${w}
          onClick=${() => act.moveRoom(i, index, dx * step, dz * step)}>${glyph}<//>`)}
    </div>
    <h4 class="map-insp-h">Its ways</h4>
    ${mine.length ? html`<ul class="map-insp-list">${mine.map((w) => {
      const other = w.a === p ? w.b : w.a;
      const lock = lockOf(w.kind, w.lock);
      return html`<li key=${w.k}><button type="button" class="map-line"
        onClick=${() => select(`/scenes/${i}/doors/${w.k}`)}><span class="map-swatch"
        style=${`background:${WAY_COLOURS[w.kind] || "#888"}`} /><span>${`${WAY_WORDS[w.kind] || w.kind} to ` +
        `${other ? other.name : "?"}`}</span>${lock ? html`<small>${lock.words}</small>` : null}</button></li>`;
    })}</ul>` : html`<p class="map-quiet">None yet.</p>`}
    <h4 class="map-insp-h">Rooms it touches</h4>
    ${meets.length ? html`<ul class="map-insp-list">${meets.map((o) => {
      const joined = mine.some((w) => w.a === o || w.b === o);
      return html`<li key=${o.index} class="map-meet"><span>${o.name}</span>${joined ? html`<small>joined</small>` :
        html`<${Button} small icon="plus" data-join=${o.name}
          onClick=${() => { const made = act.addWay(i, index, o.index); if (made) select(made); }}>Add a way<//>`}</li>`;
    })}</ul>` : html`<p class="map-quiet">None: drag it against another room to join them.</p>`}
    <${More} ptr=${ptr} label="All of the room's fields" />
  </div>`;
}
