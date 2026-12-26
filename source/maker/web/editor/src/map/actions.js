// The map's edits, each through the store and one step of the undo (a drag, an add, a delete): a room moved with its
// ways following, a way added between two rooms that meet or deleted, a room put beside another (joined by a door), a
// spawn added, moved or deleted (the entrances that name the scene's spawns kept pointing where they did). The map,
// the inspectors and the side panel share them.
import { join } from "../lib/pointer.js";
import { fresh } from "../forms/index.js";
import { navigate, select } from "../nav.js";
import { store } from "../store.js";
import { toast } from "../ui/index.js";
import { lookLike } from "../rooms/styles.js";
import * as g from "./geometry.js";

export const scenePtr = (i) => `/scenes/${i}`;
const sceneAt = (i) => store.get(scenePtr(i)) || {};
const roomName = (scene, index) => {
  const r = g.arr(scene.rooms)[index];
  return r && typeof r.name === "string" && r.name ? r.name : `room${index}`;
};

// Room `index` of scene i moved by (dx, dz) (whole cells), its ways' spots following it
export function moveRoom(i, index, dx, dz) {
  if (!dx && !dz) return false;
  const scene = sceneAt(i);
  const next = g.moveRoomInScene(scene, index, dx, dz);
  store.batch(`move room ${roomName(scene, index)}`, () => {
    store.set(join(scenePtr(i), "rooms", index), next.rooms[index]);
    for (const list of ["doors", "spawns"]) {
      g.arr(next[list]).forEach((d, k) => {
        if (d !== scene[list][k]) store.set(join(scenePtr(i), list, k), d);
      });
    }
  });
  return true;
}

// A way of `kind` between rooms a and b (indexes) where they meet; its pointer, or null (said in a toast)
export function addWay(i, a, b, kind = "door") {
  const scene = sceneAt(i);
  const plans = g.plansOf(scene);
  const pa = plans[a], pb = plans[b];
  if (!pa || !pb || a === b) return null;
  const spot = g.newWaySpot(plans, pa, pb, kind, g.placeWays(plans, scene));
  if (!spot) {
    toast(`${pa.name} and ${pb.name} don't touch: a way stands where two rooms meet. Drag one against the other ` +
          "first.", { kind: "bad" });
    return null;
  }
  const doors = g.arr(scene.doors);
  const ptr = join(scenePtr(i), "doors", doors.length);
  store.batch(`add a way from ${pa.name} to ${pb.name}`, () => {
    if (!Array.isArray(scene.doors)) store.set(join(scenePtr(i), "doors"), []);
    store.insert(join(scenePtr(i), "doors", "-"), g.wayValue(kind, pa, pb, spot));
  });
  return ptr;
}

export function deleteWay(i, k) {
  const scene = sceneAt(i);
  const w = g.arr(scene.doors)[k];
  if (!w) return;
  const words = `the ${(w.kind || "door")} from ${(w.rooms || [])[0]} to ${(w.rooms || [])[1]}`;
  select(null);
  store.remove(join(scenePtr(i), "doors", k), "delete " + words);
  toast(`Deleted ${words}.`, { action: { label: "Undo", fn: () => store.undo() } });
}

// A way's value changed (keys set to undefined are taken out), one step
export function setWay(i, k, patch, label = "change the way") {
  const ptr = join(scenePtr(i), "doors", k);
  const w = { ...(store.get(ptr) || {}) };
  for (const [key, v] of Object.entries(patch)) {
    if (v === undefined) delete w[key];
    else w[key] = v;
  }
  store.set(ptr, w, label);
}

// A small grid room beside room `index` (or the scene's last), joined to it by a door; its pointer, or null
export function addRoomBeside(i, index = null) {
  const scene = sceneAt(i);
  const plans = g.plansOf(scene);
  const rooms = g.arr(scene.rooms);
  let p = index !== null ? plans[index] : null;
  if (!p) p = [...plans].reverse().find(Boolean);
  if (!p) return null;
  const name = fresh(rooms.map((r) => r && r.name).filter(Boolean), "room");
  const b = g.roomBeside(plans, p, name);
  if (!b) {
    toast(`There's no free side by ${p.name} for a new room: move it, or choose another room first.`, { kind: "bad" });
    return null;
  }
  const ptr = join(scenePtr(i), "rooms", rooms.length);
  store.batch(`add room ${name} beside ${p.name}`, () => {
    store.insert(join(scenePtr(i), "rooms", "-"), { ...b.room, ...lookLike(rooms[p.index]) });  // (dressed as that one)
    if (!Array.isArray(scene.doors)) store.set(join(scenePtr(i), "doors"), []);
    store.insert(join(scenePtr(i), "doors", "-"), g.wayValue("door", p, b.plan, b.spot));
  });
  return ptr;
}

// A spawn's value for a spot in a room: a grid room's cell, or a box room's pos on its floor
export function spawnAt(plan, x, z, keep = {}) {
  const out = { ...keep, room: plan.name };
  delete out.cell;
  delete out.pos;
  if (plan.boxed) out.pos = [Math.round(x / 10) * 10, Math.round(plan.base), Math.round(z / 10) * 10];
  else {
    const ij = g.findCell(plan, x, z);
    out.cell = ij || [0, 0];
  }
  if (out.yaw === undefined) out.yaw = 0;
  // (the keys in the format's order: room, cell or pos, yaw, mode, name)
  const order = ["room", "cell", "pos", "yaw", "mode", "name"];
  return Object.fromEntries([...order.filter((k) => k in out).map((k) => [k, out[k]]),
                             ...Object.entries(out).filter(([k]) => !order.includes(k))]);
}

export function addSpawn(i, plan, x, z) {
  const scene = sceneAt(i);
  const spawns = g.arr(scene.spawns);
  const ptr = join(scenePtr(i), "spawns", spawns.length);
  store.batch(`add spawn ${spawns.length} in ${plan.name}`, () => {
    if (!Array.isArray(scene.spawns)) store.set(join(scenePtr(i), "spawns"), []);
    store.insert(join(scenePtr(i), "spawns", "-"), spawnAt(plan, x, z));
  });
  return ptr;
}

export function moveSpawn(i, k, plan, x, z) {
  const ptr = join(scenePtr(i), "spawns", k);
  const before = store.get(ptr) || {};
  const next = spawnAt(plan, x, z, before);
  if (JSON.stringify(next) === JSON.stringify(before)) return false;
  store.set(ptr, next, `move spawn ${k}`);
  return true;
}

// Spawn k deleted; every entrance into the scene that named a later spawn names it by its new number, and one that
// named this spawn names spawn 0 (said in the toast)
export function deleteSpawn(i, k) {
  const scene = sceneAt(i);
  const spawns = g.arr(scene.spawns);
  if (!spawns[k]) return;
  const refs = typeof scene.name === "string" ? g.entrancesTo(store.project, scene.name) : [];
  let moved = 0;
  select(null);
  store.batch(`delete spawn ${k}`, () => {
    store.remove(join(scenePtr(i), "spawns", k));
    for (const r of refs) {
      if (r.spawn < k) continue;
      if (r.spawn === k) moved++;
      store.set(r.ptr, { ...r.value, spawn: r.spawn === k ? 0 : r.spawn - 1 });
    }
  });
  toast(`Deleted spawn ${k}.${moved ? ` ${moved === 1 ? "A way in that came" : moved + " ways in that came"} in ` +
    "there now come in at spawn 0." : ""}`, { action: { label: "Undo", fn: () => store.undo() } });
}

export function openRoom(i, index) {
  navigate(join(scenePtr(i), "rooms", index));
}

// The ways in from the game's own world: each place that leads into one of the project's dungeons (a door in Termina,
// an exit sent there, a grotto hole). A game file with none has no way into its dungeons for a player
export function waysIn(project) {
  const names = new Set(g.arr(project && project.scenes).map((s) => s && s.name).filter(Boolean));
  return g.arr(project && project.places).filter((pl) => pl && typeof pl === "object" &&
    ["door", "exit", "grotto"].includes(pl.what || "door") && pl.to && names.has(pl.to.scene));
}

// A door in Termina into scene i, at its start point k: in the town where the game begins (moved on the map after),
// with the way back out to it. One step of the undo; its place's index
export function addTerminaDoor(i, k = 0) {
  const scene = sceneAt(i);
  const n = g.arr(store.get("/places")).length;
  store.batch("add a door in Termina", () => {
    if (!Array.isArray(store.get("/places"))) store.set("/places", []);
    store.insert("/places/-", { what: "door", scene: "SCENE_CLOCKTOWER", room: 0, pos: [-398, 0, -521], yaw: 157,
                                to: { scene: scene.name, spawn: k }, way_back: true });
  });
  return n;
}
