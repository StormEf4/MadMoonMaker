// The room strip (EASY.md, "The screen"): the dungeon's rooms as tiles along the bottom, each a small drawing of the
// room from above, its name and its fullness bar (the meter's, in plain words on hover); the room shown is lit, and a
// click goes to a room. "+ Room" puts a room beside the one shown, joined to it by a door (the map's own "Add a
// room", map/actions.js); the dungeon's button switches between the project's dungeons and makes a new one.
import { html, useEffect, useRef, useState } from "../lib/html.js";
import { join } from "../lib/pointer.js";
import { fresh } from "../forms/index.js";
import { useMeter } from "../checks.js";
import { navigate, useRouteState } from "../nav.js";
import { store, useProject } from "../store.js";
import { addRoomBeside } from "../map/actions.js";
import { newRoom } from "../app/outline.js";
import { FIRST_STYLE } from "../rooms/styles.js";
import { Art } from "../ui/art.js";
import { sfx } from "../ui/sfx.js";
import { tipProps } from "../ui/tip.js";
import { toast } from "../ui/index.js";
import { fullness, RoomPic } from "./roompic.js";
import { easy, roomOf, sceneOf } from "./state.js";
import { KIND_ART, an, roomName, sceneKind, sceneTitle } from "./words.js";

const arr = (v) => (Array.isArray(v) ? v : []);

// A new dungeon: one room, a start point in it and its title card's words ("Dungeon 2"), one step of the undo
export function newDungeon() {
  const scenes = arr(store.get("/scenes"));
  const name = fresh(scenes.map((s) => s && s.name).filter(Boolean), "dungeon");
  const words = `Dungeon ${scenes.length + 1}`;
  const title = fresh(Object.keys(store.get("/text") || {}), name + "_title");
  const ptr = store.batch("make a new dungeon", () => {
    if (!store.get("/text") || typeof store.get("/text") !== "object") store.set("/text", {});
    store.insert(join("/text", title), words);
    if (!Array.isArray(store.get("/scenes"))) store.set("/scenes", []);
    store.insert("/scenes/-", { name, title, kind: "dungeon", music: FIRST_STYLE.music, rooms: [newRoom([], "room1")],
                                spawns: [{ room: "room1", cell: [1, 1], yaw: 0 }] });
    return `/scenes/${store.get("/scenes").length - 1}/rooms/0`;
  });
  sfx("place");
  navigate(ptr);
  toast(`Made a new dungeon, ${words}.`, { action: { label: "Undo", fn: () => {
    store.undo();
    sfx("undo");
  } } });
  return ptr;
}

function Switcher({ si }) {
  const [open, setOpen] = useState(false);
  const box = useRef(null);
  const project = useProject();
  const scenes = arr(project && project.scenes);
  useEffect(() => {
    if (!open) return undefined;
    const away = (e) => box.current && !box.current.contains(e.target) && setOpen(false);
    const esc = (e) => e.key === "Escape" && setOpen(false);
    document.addEventListener("pointerdown", away);
    document.addEventListener("keydown", esc);
    return () => {
      document.removeEventListener("pointerdown", away);
      document.removeEventListener("keydown", esc);
    };
  }, [open]);
  const scene = scenes[si];
  const kind = sceneKind(scene);
  return html`<div class="es-dungeon" ref=${box}>
    <button type="button" id="es-dungeon" class="es-dungeon-btn" aria-expanded=${open}
      onClick=${() => setOpen(!open)} ...${tipProps(scenes.length > 1 ? "Your dungeons: switch to another, or make " +
        "a new one" : "Your dungeon: make another one here", "above")}>
      <${Art} name=${KIND_ART[kind]} size=${34} />
      <span class="es-dungeon-words"><b>${sceneTitle(project, si)}</b><small>${an(kind)}${scenes.length > 1 ?
        `, ${si + 1} of ${scenes.length}` : ""}</small></span>
      <${Art} name="ui:chevron" size=${16} class="es-chev" />
    </button>
    ${open ? html`<div class="ez-pop es-dungeon-list" role="menu">
      ${scenes.map((s, i) => html`<button type="button" role="menuitem" key=${i}
        class=${i === si ? "on" : ""} data-scene=${i} onClick=${() => {
          setOpen(false);
          sfx("pick");
          navigate(arr(s && s.rooms).length ? `/scenes/${i}/rooms/0` : `/scenes/${i}`);
        }}><${Art} name=${KIND_ART[sceneKind(s)]} size=${28} /><span><b>${sceneTitle(project, i)}</b>
        <small>${an(sceneKind(s))}, ${arr(s && s.rooms).length} ${arr(s && s.rooms).length === 1 ? "room" :
          "rooms"}</small></span></button>`)}
      <button type="button" role="menuitem" id="es-new-dungeon" onClick=${() => {
        setOpen(false);
        newDungeon();
      }}><${Art} name="ui:new" size=${28} /><span><b>New dungeon</b><small>One empty room to start from</small>
        </span></button>
    </div>` : null}
  </div>`;
}

function Tile({ si, ri, room, scene, here, full }) {
  const name = roomName(room, ri);
  const ptr = `/scenes/${si}/rooms/${ri}`;
  const ref = useRef(null);
  useEffect(() => {
    // (the strip scrolls to the room you're in: only the strip, never the page around it)
    const el = ref.current;
    const row = el && el.closest(".es-tiles");
    if (!here || !row) return;
    const r = el.getBoundingClientRect();
    const c = row.getBoundingClientRect();
    if (r.left < c.left) row.scrollLeft -= c.left - r.left + 8;
    else if (r.right > c.right) row.scrollLeft += r.right - c.right + 8;
  }, [here]);
  return html`<button type="button" ref=${ref} class=${"es-tile" + (here ? " here" : "")} data-room=${ptr}
    aria-current=${here ? "page" : null} onClick=${() => {
      if (!here) sfx("pick");
      navigate(ptr);
    }} ...${tipProps(`${name}${here ? " (you're here)" : ": click to go there"}.${full ? " " + full.words : ""}`,
      "above")}>
    <${RoomPic} room=${room} index=${ri} scene=${scene} width=${104} height=${56} />
    <span class="es-tile-words">
      <span class="es-tile-name">${name}</span>
      <span class=${"es-full " + (full ? full.level : "none")} data-full=${full ? full.pct : ""}
        ...${tipProps(full ? full.words : "How full this room is shows once your dungeon is checked.", "above")}>
        <span class="es-full-fill" style=${{ width: (full ? Math.min(100, full.share * 100) : 0) + "%" }}></span>
      </span>
    </span>
  </button>`;
}

export function RoomStrip() {
  const route = useRouteState();
  const project = useProject();
  const meter = useMeter();
  const here = roomOf(route.ptr);
  const scenes = arr(project && project.scenes);
  let si = sceneOf(route.ptr);
  if (!scenes[si]) si = 0;
  const scene = scenes[si];
  const rooms = arr(scene && scene.rooms);
  const add = () => {
    const at = here && here.si === si ? here.ri : easy.lastRoom && roomOf(easy.lastRoom) &&
      roomOf(easy.lastRoom).si === si ? roomOf(easy.lastRoom).ri : rooms.length - 1;
    const from = rooms[at];
    const ptr = addRoomBeside(si, at);
    if (!ptr) return;
    sfx("place");
    const back = `/scenes/${si}/rooms/${at}`;
    navigate(ptr);
    toast(`Added a room beside ${roomName(from, at)}, joined to it by a door.`, { action: { label: "Undo", fn: () => {
      store.undo();
      sfx("undo");
      navigate(back, { replace: true });
    } } });
  };
  if (!scene) {
    return html`<footer class="easy-strip empty">
      <p>Your project has no dungeon yet.</p>
      <button type="button" class="ez-btn ez-primary" onClick=${newDungeon}><${Art} name="ui:new" size=${22} />
        Make a dungeon</button>
    </footer>`;
  }
  return html`<footer class="easy-strip" aria-label="the dungeon's rooms">
    <${Switcher} si=${si} />
    <div class="es-tiles" role="list">
      ${rooms.map((r, ri) => html`<${Tile} key=${ri} si=${si} ri=${ri} room=${r} scene=${scene}
        here=${!!here && here.si === si && here.ri === ri} full=${fullness(meter.measures, si, ri)} />`)}
    </div>
    <button type="button" id="es-add-room" class="es-add" onClick=${add}
      ...${tipProps("Add a room beside this one, joined to it by a door", "above")}>
      <${Art} name="ui:room-add" size=${30} /><span>Room</span></button>
  </footer>`;
}
