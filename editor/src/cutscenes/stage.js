// The cutscene maker's preview (README.md, "Cutscenes"): the cutscene's scene in 3D (Room3D, makerkit's preview),
// seen through the film's camera at the playhead, or looked round freely with the film's camera shown in it. Over it,
// where Link and the people are then (their marks, by name), the box of words up, the screen's fade or flash, and the
// music and sounds. Each of them stands as the rig's mannequin (rig.js), posed as their pose clips have them then. A
// spot field waiting for a click ("Choose in the view") takes the point clicked.
import { html, useEffect, useLayoutEffect, useRef } from "../lib/html.js";
import * as THREE from "../lib/three.js";
import { Room3D } from "../rooms/room3d.js";
import { usePreview } from "../rooms/view.js";
import { SOUNDS, animWords, messageText, songWords, whoWords, word } from "./model.js";
import { HEIGHTS, mannequin } from "./rig.js";

const LINK_H = 70, PERSON_H = 80;  // a mark's height over the feet

/**
 * The cast's mannequins in a view's scene: stand(scene, cast) makes one as someone comes in, puts each where they are
 * and poses it; `root(who)` one's; dispose() with the view. `ghost` how solid they are, for ones seen through
 */
export function castFigures(ghost = 0) {
  const group = new THREE.Group();
  group.name = ghost ? "cutscene-ghosts" : "cutscene-cast";
  if (!ghost) {
    group.add(new THREE.HemisphereLight(0xffffff, 0x554466, 2.4));
    const sun = new THREE.DirectionalLight(0xffffff, 1.2);
    sun.position.set(0.4, 1, 0.6);
    group.add(sun);
  }
  const all = {};  // {name: [look, mannequin]}
  const gone = (who) => {
    group.remove(all[who][1].root);
    all[who][1].dispose();
    delete all[who];
  };
  return {
    stand(scene, cast) {
      if (group.parent !== scene) scene.add(group);
      for (const [who, c] of Object.entries(cast)) {
        if (all[who] && all[who][0] !== c.look) gone(who);
        if (!all[who]) {
          const m = mannequin(who === "link" ? { body: 0x9fd38a, joint: 0x2f6b3a, ghost } : { ghost });
          group.add(m.root);
          all[who] = [c.look, m];
        }
        const m = all[who][1];
        m.root.position.set(c.pos[0], c.pos[1], c.pos[2]);
        m.root.rotation.set(0, (c.yaw * Math.PI) / 180, 0);
        m.setHeight(HEIGHTS[c.look] || 66);
        m.pose((c.look !== "model" && c.pose) || {}, c.lift || 0);
      }
      for (const who of Object.keys(all)) if (!cast[who]) gone(who);
    },
    root: (who) => (all[who] ? all[who][1].root : null),
    dispose() {
      for (const who of Object.keys(all)) gone(who);
      if (group.parent) group.parent.remove(group);
    },
  };
}

// What a film leaves out of the room's markers: its people (their figures stand in it), where Link comes in, and the
// spots that make things happen
export const inFilm = (m) => m.type !== "spawn" && !(m.type === "thing" && (m.kind === "person" || m.kind === "event"));

export function Stage({ project, film, si, through, picking, onPick, onFree, stageRef, waiting }) {
  const preview = usePreview(si, null, "scene", si >= 0);
  const handle = useRef(null);
  const box = useRef(null);
  const marks = useRef({});
  const figures = useRef(null);  // the cast's mannequins (castFigures)

  useEffect(() => () => {
    if (figures.current) figures.current.dispose();
    figures.current = null;
  }, []);

  // The view: through the film's camera (a shake added), then the marks put where their people are on the screen
  const aim = () => {
    const h = handle.current;
    if (!h) return;
    const cam = film.camera;
    if (through) {
      const t = performance.now() / 1000;
      const j = film.shake ? [Math.sin(t * 61) * film.shake, Math.sin(t * 47 + 1) * film.shake * 0.6,
                              Math.cos(t * 53) * film.shake] : [0, 0, 0];
      h.camera.position.set(cam.eye[0] + j[0], cam.eye[1] + j[1], cam.eye[2] + j[2]);
      h.controls.target.set(cam.look[0] + j[0] * 0.5, cam.look[1] + j[1] * 0.5, cam.look[2] + j[2] * 0.5);
      h.camera.fov = cam.fov;
      h.camera.near = 5;
      h.camera.far = 60000;
      h.camera.updateProjectionMatrix();
      h.camera.lookAt(h.controls.target);
      h.camera.updateMatrixWorld();
      h.controls.enabled = false;
    } else h.controls.enabled = true;
    if (h.scene) {
      if (!figures.current) figures.current = castFigures();
      figures.current.stand(h.scene, film.cast);
    }
    h.render();
    const rect = box.current ? box.current.getBoundingClientRect() : null;
    if (!rect) return;
    const place = (el, p) => {
      if (!el) return;
      const s = p ? h.screenOf(p) : null;
      if (!s || s[0] < rect.left - 20 || s[0] > rect.right + 20 || s[1] < rect.top - 20 || s[1] > rect.bottom + 20) {
        el.style.display = "none";
        return;
      }
      el.style.display = "";
      el.style.transform = `translate(${s[0] - rect.left}px, ${s[1] - rect.top}px)`;
    };
    for (const [who, c] of Object.entries(film.cast)) {
      place(marks.current[who], [c.pos[0], c.pos[1] + (c.lift || 0) + (who === "link" ? LINK_H : PERSON_H), c.pos[2]]);
    }
    place(marks.current["@eye"], through ? null : cam.eye);
    place(marks.current["@look"], through ? null : cam.look);
  };
  useLayoutEffect(aim);

  // Its handle for the inspector: the view as it is (to set a shot from) and the film's camera
  stageRef.current = {
    view() {
      const h = handle.current;
      if (!h) return null;
      const r = (v) => [Math.round(v.x), Math.round(v.y), Math.round(v.z)];
      return { eye: r(h.camera.position), look: r(h.controls.target) };
    },
  };

  const words = film.words;
  const said = words ? messageText(project, words.text).replace(/\{[^}]*\}/g, "") : "";
  const cover = film.cover;
  const speaking = words && words.who ? words.who : null;
  return html`<div class=${"ct-stage" + (through ? " through" : " free") + (picking ? " picking" : "")} ref=${box}
      data-through=${through}>
    <${Room3D} preview=${preview.answer} room=${null} onPick=${(pick) => {
        if (picking && pick && Array.isArray(pick.pos)) onPick(pick.pos.map((n) => Math.round(n)));
      }} onReady=${(h) => {
        handle.current = h;
        h.marksShown(inFilm);
        aim();
      }} />
    ${!preview.answer ? html`<div class="ct-stage-state">${preview.error ? "The 3D view will come once the scene " +
      "can be built: " + preview.error : "Drawing the scene..."}</div>` : null}
    <div class="ct-cover" style=${{ background: `rgb(${cover.rgb.join(",")})`, opacity: cover.alpha / 255 }} />
    <div class="ct-marks" aria-hidden="true">
      ${Object.entries(film.cast).map(([who, c]) => html`<div key=${who} ref=${(el) => (marks.current[who] = el)}
        class=${"ct-mark" + (who === "link" ? " link" : "") + (speaking === who ? " speaking" : "")} data-mark=${who}>
        <span>${whoWords(who)}${c.walking ? ` (${c.walking}s)` : c.act ? ": " + animWords(c.act).toLowerCase() : ""}${c.pose &&
          Object.keys(c.pose).length ? ", posed" : ""}
        </span></div>`)}
      <div class="ct-mark cam" ref=${(el) => (marks.current["@eye"] = el)}><span>Film's camera</span></div>
      <div class="ct-mark look" ref=${(el) => (marks.current["@look"] = el)}><span>It looks here</span></div>
    </div>
    ${film.sounds.length || film.music ? html`<div class="ct-sounds">${film.music ? html`<span>${"\u266a"} ${
      songWords(film.music)}</span>` : null}${film.sounds.filter((s) => s.do === "sound").map((s, i) => html`<span
      key=${i}>${"\ud83d\udd0a"} ${word(SOUNDS, s.sound)}</span>`)}${film.sounds.some((s) => s.do === "silence") ?
      html`<span>Music fading out</span>` : null}</div>` : null}
    ${words ? html`<div class="ct-words" data-words=${words.text || ""}>
      ${speaking ? html`<b class="ct-words-who">${whoWords(speaking)}</b>` : null}
      <p>${said || "(no words yet)"}</p>
      ${words.wait ? html`<span class="ct-words-a" title="The film waits at this clip's end for the player to close the box">
        ${waiting ? "Waiting for the player: press Play to go on" : "Waits for A"}</span>` : null}
    </div>` : null}
    ${picking ? html`<div class="ct-pick-note">${picking}: click it in the view. <button type="button"
      onClick=${() => onPick(null)}>Cancel</button></div>` : null}
  </div>
  <div class="ct-stage-tools">
    <button type="button" class=${"ct-chip" + (through ? " on" : "")} aria-pressed=${through} data-view="through"
      onClick=${() => onFree(false)} title="See it as the player will">Through the camera</button>
    <button type="button" class=${"ct-chip" + (through ? "" : " on")} aria-pressed=${!through} data-view="free"
      onClick=${() => onFree(true)} title="Drag to look round, right-drag to slide, the wheel to zoom">Look around</button>
  </div>`;
}
