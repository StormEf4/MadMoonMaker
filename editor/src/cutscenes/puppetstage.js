// The puppet studio's set (README.md, "Puppets"): the cutscene's scene in 3D with its dolls standing in it, the ghost
// of the picture before behind them, and the chosen doll's handles over them: small round buttons on its hands, feet,
// elbows, knees, head, chest and hips, one on the floor that slides it and one that turns it. A handle dragged moves
// the doll as it's dragged (puppet.js's `pull`), in the plane facing the camera (along the floor for the last two), and
// the project changes once, as it's let go. A click on another doll takes that one; a drag on the set looks round it.
import { html, useEffect, useLayoutEffect, useRef } from "../lib/html.js";
import * as THREE from "../lib/three.js";
import { Room3D } from "../rooms/room3d.js";
import { usePreview } from "../rooms/view.js";
import { FLOOR_HANDLES, HANDLES, places, pull, scaleOf, toWorld, turnsOf } from "./puppet.js";
import { HEIGHTS, MISSING } from "./rig.js";
import { castFigures, inFilm } from "./stage.js";
import { whoWords } from "./model.js";

const RAD = Math.PI / 180;
const GHOST = 0.26;       // how solid a ghost is
const TURN_OUT = 34;      // how far in front of it the turning handle is
const CLICK = 4;          // px: a press that moves less is a click
const GRAB = { left_hand: "hand", right_hand: "hand", left_foot: "foot", right_foot: "foot", head: "head", look: "look",
               chest: "chest", hips: "hips", move: "move", turn: "turn" };

// The views: [id, words, how far round from the way the chosen doll faces, everyone in it]
export const VIEWS = [["front", "Front", 20], ["side", "Side", 90], ["back", "Back", 200], ["all", "Everyone", 20, true]];

/**
 * `dolls` {who: {pos, yaw, lift, bends, look}}, `ghosts` the same or null, `picked` the one with the handles, `camera`
 * the film's to look through (null: look round), `busy` a film playing (no handles), `onDoll(who, doll, handle)` one
 * moved, `onTouch(handle)` a handle clicked, `plant` the feet kept where they are, `picking` words while a spot's
 * wanted (`onSpot(pos)`, or null: given up), `stageRef` its `look(way, all, who)`
 */
export function PuppetStage({ si, dolls, ghosts, picked, camera, busy, plant, picking, onSpot, onPick, onDoll, onTouch,
                              stageRef }) {
  const preview = usePreview(si, null, "scene", si >= 0);
  const handle = useRef(null);
  const box = useRef(null);
  const dots = useRef({});
  const marks = useRef({});
  const figures = useRef(null);  // {cast, ghosts, ring}
  const drag = useRef(null);     // {who, id, start, doll, plane, offset, moved}
  const framed = useRef(false);
  const now = useRef({});
  now.current = { dolls, picked, busy, onPick, picking, camera };

  useEffect(() => () => {
    const f = figures.current;
    figures.current = null;
    if (!f) return;
    f.cast.dispose();
    f.ghosts.dispose();
    f.ring.geometry.dispose();
    f.ring.material.dispose();
    f.ring.removeFromParent();
  }, []);

  const shownDolls = () => {
    const d = drag.current;
    return d ? { ...now.current.dolls, [d.who]: { ...now.current.dolls[d.who], ...d.doll } } : now.current.dolls;
  };
  const asCast = (list) => Object.fromEntries(Object.entries(list).map(([who, d]) => [who, { ...d, pose: d.bends }]));

  // The handles put where the chosen doll's hands, feet and the rest are on the screen
  const place = () => {
    const h = handle.current;
    const rect = box.current && box.current.getBoundingClientRect();
    if (!h || !rect) return;
    const put = (el, v) => {
      if (!el) return;
      const s = v && h.screenOf([v.x, v.y, v.z]);
      const off = !s || s[0] < rect.left || s[0] > rect.right || s[1] < rect.top || s[1] > rect.bottom;
      el.style.display = off ? "none" : "";
      if (!off) el.style.transform = `translate(${s[0] - rect.left}px, ${s[1] - rect.top}px)`;
    };
    const list = shownDolls();
    const doll = list[now.current.picked];
    if (doll) {
      const scale = scaleOf(doll.look);
      const at = places(turnsOf(doll.bends));
      for (const [id, , spot] of HANDLES) put(dots.current[id], toWorld(doll, scale, at[spot]));
      put(dots.current.move, new THREE.Vector3(...doll.pos));
      put(dots.current.turn, new THREE.Vector3(doll.pos[0] + Math.sin(doll.yaw * RAD) * TURN_OUT, doll.pos[1],
                                               doll.pos[2] + Math.cos(doll.yaw * RAD) * TURN_OUT));
    }
    for (const [who, d] of Object.entries(list)) {
      put(marks.current[who], new THREE.Vector3(d.pos[0], d.pos[1] + d.lift + (HEIGHTS[d.look] || 66) + 12, d.pos[2]));
    }
  };

  const draw = () => {
    const h = handle.current;
    if (!h || !h.scene) return;
    let f = figures.current;
    if (!f) {
      const ring = new THREE.Mesh(new THREE.RingGeometry(TURN_OUT - 0.7, TURN_OUT + 0.7, 48).rotateX(-Math.PI / 2),
                                  new THREE.MeshBasicMaterial({ color: 0xf3c34d, transparent: true, opacity: 0.8,
                                                                side: THREE.DoubleSide }));
      f = figures.current = { cast: castFigures(), ghosts: castFigures(GHOST), ring };
    }
    const list = shownDolls();
    f.cast.stand(h.scene, asCast(list));
    f.ghosts.stand(h.scene, asCast(ghosts || {}));
    const doll = list[picked];
    f.ring.visible = !!doll && !busy && !camera;
    if (doll) f.ring.position.set(doll.pos[0], doll.pos[1] + 0.6, doll.pos[2]);
    if (f.ring.parent !== h.scene) h.scene.add(f.ring);
    if (camera) {
      h.camera.position.set(...camera.eye);
      h.controls.target.set(...camera.look);
      h.camera.fov = camera.fov;
      h.camera.near = 5;
      h.camera.far = 60000;
      h.camera.updateProjectionMatrix();
      h.camera.lookAt(h.controls.target);
      h.camera.updateMatrixWorld();
    }
    h.controls.enabled = !camera;
    h.render();
    place();
  };
  useLayoutEffect(draw);

  // The view turned to the chosen doll (or `who`), or to all of them: `way` degrees round from the way it faces
  const look = (way, all, who) => {
    const h = handle.current;
    const list = Object.values(now.current.dolls);
    if (!h || !list.length) return;
    const mid = new THREE.Vector3();
    for (const d of list) mid.add(new THREE.Vector3(...d.pos));
    mid.divideScalar(list.length);
    const wide = Math.max(...list.map((d) => Math.hypot(d.pos[0] - mid.x, d.pos[2] - mid.z)));
    const first = now.current.dolls[who] || now.current.dolls[now.current.picked] || list[0];
    const tall = HEIGHTS[first.look] || 66;
    const near = all ? mid : new THREE.Vector3(...first.pos);
    if (!all) near.y += first.lift;
    // (one doll fills most of the set's height, room left for its arms up; all of them, its width)
    const dist = all ? 190 + wide * 1.7 : tall * 2.1 + 16;
    const a = (first.yaw + way) * RAD;
    h.camera.fov = 45;
    h.camera.near = 4;
    h.camera.far = 60000;
    h.camera.updateProjectionMatrix();
    h.controls.target.set(near.x, near.y + tall * 0.55, near.z);
    h.camera.position.set(near.x + Math.sin(a) * dist, near.y + tall * 0.55 + dist * (all ? 0.3 : 0.12), near.z + Math.cos(a) * dist);
    h.controls.update();
    h.camera.updateMatrixWorld();
    h.render();
    place();
  };
  stageRef.current = { look };

  const rayAt = (e) => {
    const h = handle.current;
    const rect = h.canvas.getBoundingClientRect();
    const ray = new THREE.Raycaster();
    ray.setFromCamera(new THREE.Vector2(((e.clientX - rect.left) / rect.width) * 2 - 1,
                                        -((e.clientY - rect.top) / rect.height) * 2 + 1), h.camera);
    return ray;
  };

  // A handle taken: its plane, then the doll pulled along it till it's let go
  const grab = (e, id) => {
    const h = handle.current;
    const doll = dolls[picked];
    if (e.button !== 0 || !h || !doll) return;
    e.preventDefault();
    e.stopPropagation();
    const floor = id === "move" || id === "turn";
    const scale = scaleOf(doll.look);
    const spot = id === "move" ? new THREE.Vector3(...doll.pos) : id === "turn" ?
      new THREE.Vector3(doll.pos[0] + Math.sin(doll.yaw * RAD) * TURN_OUT, doll.pos[1],
                        doll.pos[2] + Math.cos(doll.yaw * RAD) * TURN_OUT) :
      toWorld(doll, scale, places(turnsOf(doll.bends))[HANDLES.find((k) => k[0] === id)[2]]);
    const normal = floor ? new THREE.Vector3(0, 1, 0) : h.camera.getWorldDirection(new THREE.Vector3());
    const plane = new THREE.Plane().setFromNormalAndCoplanarPoint(normal, spot);
    const hit = rayAt(e).ray.intersectPlane(plane, new THREE.Vector3());
    drag.current = { who: picked, id, start: doll, doll: {}, plane, offset: hit ? spot.clone().sub(hit) : null,
                     x: e.clientX, y: e.clientY, moved: false };
    e.currentTarget.setPointerCapture(e.pointerId);
    e.currentTarget.focus({ preventScroll: true });
  };
  const move = (e) => {
    const d = drag.current;
    if (!d) return;
    if (!d.moved && Math.hypot(e.clientX - d.x, e.clientY - d.y) < CLICK) return;
    d.moved = true;
    const hit = rayAt(e).ray.intersectPlane(d.plane, new THREE.Vector3());
    if (!hit) return;
    if (!d.offset) d.offset = new THREE.Vector3();
    d.doll = pull(d.start, d.start.look, d.id, hit.add(d.offset), { plant });
    draw();
  };
  const drop = () => {
    const d = drag.current;
    drag.current = null;
    if (!d) return;
    if (d.moved && d.doll.pos) onDoll(d.who, d.doll, d.id);
    else onTouch(d.id);
    draw();
  };

  // A click on a doll's body takes it (a drag looks round, the view's own)
  useEffect(() => {
    const el = box.current;
    let down = null;
    const onDown = (e) => (down = e.button === 0 ? [e.clientX, e.clientY] : null);
    const onUp = (e) => {
      const n = now.current;
      if (!down || n.busy || n.picking || n.camera || !figures.current || !handle.current || e.target.tagName !== "CANVAS") return;
      if (Math.hypot(e.clientX - down[0], e.clientY - down[1]) >= CLICK) return;
      const ray = rayAt(e);
      let best = null;
      for (const who of Object.keys(n.dolls)) {
        const root = figures.current.cast.root(who);
        const hit = root && ray.intersectObject(root, true)[0];
        if (hit && (!best || hit.distance < best[1])) best = [who, hit.distance];
      }
      if (best) n.onPick(best[0]);
    };
    el.addEventListener("pointerdown", onDown, true);
    el.addEventListener("pointerup", onUp, true);
    return () => {
      el.removeEventListener("pointerdown", onDown, true);
      el.removeEventListener("pointerup", onUp, true);
    };
  }, []);

  const placer = useRef(place);
  placer.current = place;
  const shown = dolls[picked] && !busy && !camera && !picking;
  const missing = shown ? MISSING[dolls[picked].look] || [] : [];
  const dot = (id, words) => html`<button type="button" key=${id} ref=${(el) => (dots.current[id] = el)}
    class=${"pp-dot pp-" + (GRAB[id] || "bend")} data-handle=${id} title=${words} aria-label=${words}
    onPointerDown=${(e) => grab(e, id)} onPointerMove=${move} onPointerUp=${drop} onPointerCancel=${drop} />`;
  return html`<div class=${"ct-stage pp-stage" + (picking ? " picking" : "")} ref=${box}>
    <${Room3D} preview=${preview.answer} room=${null} onPick=${(pick) => {
        if (picking && pick && Array.isArray(pick.pos)) onSpot(pick.pos.map((n) => Math.round(n)));
      }} onReady=${(h) => {
        if (handle.current !== h) h.controls.addEventListener("change", () => placer.current());
        handle.current = h;
        h.marksShown(inFilm);
        if (preview.answer && !framed.current) {
          framed.current = true;
          look(20);
        }
        draw();
      }} />
    ${!preview.answer ? html`<div class="ct-stage-state">${preview.error ? "The set will come once the scene can be " +
      "built: " + preview.error : "Setting the stage..."}</div>` : null}
    <div class="ct-marks" aria-hidden="true">
      ${busy || Object.keys(dolls).length < 2 ? null : Object.keys(dolls).map((who) => html`<div key=${who}
        ref=${(el) => (marks.current[who] = el)} class=${"ct-mark" + (who === picked ? " speaking" : "")}
        data-doll-mark=${who}><span>${whoWords(who)}</span></div>`)}
    </div>
    <div class="pp-dots">
      ${shown ? [...FLOOR_HANDLES.map(([id, words]) => dot(id, words)),
                 ...HANDLES.filter((k) => !missing.includes(k[3])).map(([id, words]) => dot(id, words))] : null}
    </div>
    ${picking ? html`<div class="ct-pick-note">${picking}: click it on the floor. <button type="button"
      onClick=${() => onSpot(null)}>Cancel</button></div>` : null}
  </div>`;
}
