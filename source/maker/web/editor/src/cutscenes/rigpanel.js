// The cutscene maker's rig panel (README.md, "Cutscenes"): a pose clip made like a keyframed layer in an animation
// program. A mannequin (rig.js) shows the pose at the playhead; a joint is picked by a click on it (or from the
// list) and bent with three sliders in plain words, and a bend made where there's no key makes one there (auto-key).
// The clip's keys are diamonds on a strip: a click goes to one, and each key has its ease and how far it takes them:
// ahead, aside, up, spun round, head over heels. Ready poses put a key at the playhead; ready animations (movepick.js)
// fill the clip with theirs. Mirror, reset and copy and paste work on the pose at the
// playhead. Every change is one step of the undo; a slider shows its bend live and keeps it when let go.
import { html, useEffect, useRef, useState } from "../lib/html.js";
import * as THREE from "../lib/three.js";
import { EzSection, Toggle, WordSlider } from "../people/easy-ui.js";
import { sfx } from "../ui/sfx.js";
import { FPS, arr, obj, round1 } from "./model.js";
import { HEIGHTS, JOINTS, JOINT_IDS, KEY_EASES, MISSING, POSES, bendOf, flipped, mannequin, poseAt,
         travelAt } from "./rig.js";
import { mirrorBends } from "./puppet.js";
import { MovePicker } from "./movepick.js";
import { TIMES_MAX, moveOf, timesOf } from "./moves.js";

export const KEYS_MAX = 12000;  // a cutscene's pose keys at most (the runtime's EN_MAKER_CUTSCENE_KEYS; makerkit's)
const FRAME = 1 / FPS;
const snap = (t) => Math.round(t * FPS) / FPS;
const clean = (bends) => {
  const out = {};
  for (const j of JOINT_IDS) {
    const b = bendOf(bends, j).map((n) => Math.round(n));
    if (b.some((n) => n)) out[j] = b;
  }
  return out;
};
// What a key says of where it takes them, in whole numbers, nothing said for nothing
function cleanTravel({ move, spin, flip }) {
  const out = {};
  const m = (Array.isArray(move) ? move : [0, 0, 0]).map((n) => Math.round(n * 10) / 10 || 0);
  if (m.some((n) => n)) out.move = m;
  if (Math.round(spin || 0)) out.spin = Math.round(spin);
  if (Math.round(flip || 0)) out.flip = Math.round(flip);
  return out;
}
let clipboard = null;  // a pose copied (its bends), for Paste
// Where a key takes them: [name, words, its place in "move" (or its own name), least, most, step, ends, in words]
const far = (a, b) => (v) => (v ? `${Math.abs(Math.round(v))} ${v > 0 ? a : b}` : "Where they stood");
const turns = (v) => (v ? `${Math.round(v)}\u00b0${Math.abs(v) >= 360 ? ` (${round1(Math.abs(v) / 360)} turns)` : ""}` : "None");
const TRAVELS = [
  ["ahead", "Ahead or back", 2, -600, 600, 5, ["Back", "Ahead"], far("ahead", "back")],
  ["up", "Off the ground", 1, -60, 400, 2, ["Down", "Up high"], (v) => (v ? `${Math.round(v)} ${v > 0 ? "up" : "down"}` :
    "On the ground")],
  ["aside", "To the side", 0, -600, 600, 5, ["Their right", "Their left"], far("to their left", "to their right")],
  ["spin", "Spun round", "spin", -1080, 1080, 15, ["To the right", "To the left"], turns],
  ["flip", "Head over heels", "flip", -1080, 1080, 15, ["Backward", "Forward"], turns],
];

// ------------------------------------------------------------------------------------------------- the viewport

// The mannequin in a small 3D view of its own: dragged round, a click picks a joint
function RigView({ bends, travel, picked, onPick, height, missing }) {
  const box = useRef(null);
  const view = useRef(null);
  useEffect(() => {
    const el = box.current;
    let renderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    } catch (e) {
      view.current = null;
      return undefined;
    }
    renderer.setPixelRatio(window.devicePixelRatio || 1);
    const canvas = renderer.domElement;
    canvas.style.cssText = "display:block;width:100%;height:100%;touch-action:none;cursor:grab";
    el.appendChild(canvas);
    const scene = new THREE.Scene();
    scene.add(new THREE.HemisphereLight(0xffffff, 0x554466, 2.2));
    const sun = new THREE.DirectionalLight(0xffffff, 1.6);
    sun.position.set(40, 90, 70);
    scene.add(sun);
    const floor = new THREE.Mesh(new THREE.CircleGeometry(26, 32).rotateX(-Math.PI / 2),
                                 new THREE.MeshBasicMaterial({ color: 0x8a82c0, transparent: true, opacity: 0.25 }));
    scene.add(floor);
    const css = getComputedStyle(el);
    const colour = (v, d) => {
      const s = css.getPropertyValue(v).trim();
      return s ? new THREE.Color(s).getHex() : d;
    };
    const m = mannequin({ body: colour("--rig-body", 0xe6dcc3), joint: colour("--rig-joint", 0x6b5fa8),
                          picked: colour("--rig-picked", 0xf2c14e) });
    scene.add(m.root);
    const camera = new THREE.PerspectiveCamera(35, 1, 1, 2000);
    const state = { yaw: 25, tilt: 12, dist: 175, m, renderer, camera, scene, canvas, frame: 0, up: 0 };
    const draw = () => {
      state.frame = 0;
      const r = state.yaw * Math.PI / 180, t = state.tilt * Math.PI / 180;
      const cy = 33 + state.up;
      camera.position.set(Math.sin(r) * Math.cos(t) * state.dist, cy + Math.sin(t) * state.dist,
                          Math.cos(r) * Math.cos(t) * state.dist);
      camera.lookAt(0, cy, 0);
      renderer.render(scene, camera);
    };
    state.render = () => {
      if (!state.frame) state.frame = requestAnimationFrame(draw);
    };
    const resize = new ResizeObserver(() => {
      const w = Math.max(1, el.clientWidth), h = Math.max(1, el.clientHeight);
      renderer.setSize(w, h, false);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      state.render();
    });
    resize.observe(el);
    // A drag turns the view; a click (no drag) picks the joint under it
    let down = null;
    const ray = new THREE.Raycaster();
    const onDown = (e) => {
      down = { x: e.clientX, y: e.clientY, yaw: state.yaw, tilt: state.tilt, moved: false };
      canvas.setPointerCapture(e.pointerId);
    };
    const onMove = (e) => {
      if (!down) return;
      const dx = e.clientX - down.x, dy = e.clientY - down.y;
      if (Math.hypot(dx, dy) > 4) down.moved = true;
      if (!down.moved) return;
      state.yaw = down.yaw - dx * 0.6;
      state.tilt = Math.max(-40, Math.min(70, down.tilt + dy * 0.4));
      state.render();
    };
    const onUp = (e) => {
      const d = down;
      down = null;
      if (!d || d.moved) return;
      const rect = canvas.getBoundingClientRect();
      ray.setFromCamera(new THREE.Vector2(((e.clientX - rect.left) / rect.width) * 2 - 1,
                                          -((e.clientY - rect.top) / rect.height) * 2 + 1), camera);
      const hit = ray.intersectObject(m.root, true).find((h) => h.object.userData.joint);
      if (hit) state.onPick(hit.object.userData.joint);
    };
    const onWheel = (e) => {
      e.preventDefault();
      state.dist = Math.max(70, Math.min(420, state.dist * (e.deltaY > 0 ? 1.1 : 0.9)));
      state.render();
    };
    canvas.addEventListener("pointerdown", onDown);
    canvas.addEventListener("pointermove", onMove);
    canvas.addEventListener("pointerup", onUp);
    canvas.addEventListener("wheel", onWheel, { passive: false });
    view.current = state;
    return () => {
      resize.disconnect();
      if (state.frame) cancelAnimationFrame(state.frame);
      canvas.removeEventListener("pointerdown", onDown);
      canvas.removeEventListener("pointermove", onMove);
      canvas.removeEventListener("pointerup", onUp);
      canvas.removeEventListener("wheel", onWheel);
      m.dispose();
      floor.geometry.dispose();
      floor.material.dispose();
      renderer.dispose();
      renderer.forceContextLoss();
      canvas.remove();
      view.current = null;
    };
  }, []);
  const v = view.current;
  if (v) {
    v.onPick = onPick;
    v.m.setHeight(height);
    // (followed as it goes up, turned as it spins; where it goes over the floor is the film's to show)
    v.m.root.rotation.y = (travel.spin * Math.PI) / 180;
    v.m.pose(flipped(bends, travel.flip), travel.move[1]);
    v.up = Math.max(0, travel.move[1] - 20);
    v.m.pick(picked);
    for (const [j, ball] of Object.entries(v.m.balls)) ball.visible = !missing.includes(j);
    v.render();
  }
  // (drawn again once the view is made: the first render had none)
  const [, ready] = useState(0);
  useEffect(() => ready(1), []);
  const turn = (yaw) => {
    if (!view.current) return;
    view.current.yaw = yaw;
    view.current.tilt = 12;
    view.current.render();
  };
  return html`<div class="ct-rig-view">
    <div class="ct-rig-canvas" ref=${box} data-rig-view="" title="Click a joint to pick it; drag to turn round"></div>
    <div class="ct-rig-turns">
      <button type="button" class="ct-chip" onClick=${() => turn(25)}>Front</button>
      <button type="button" class="ct-chip" onClick=${() => turn(90)}>Side</button>
      <button type="button" class="ct-chip" onClick=${() => turn(180)}>Back</button>
    </div>
  </div>`;
}

// ------------------------------------------------------------------------------------------------- a joint's sliders

export function BendSlider({ joint, axis, words, value, onLive, onDone }) {
  return html`<div class="ct-bend" data-bend=${`${joint}/${axis}`}>
    <div class="ct-bend-head"><span>${words}</span><strong>${Math.round(value)}\u00b0</strong>
      ${value ? html`<button type="button" class="ct-ib" title="Back to 0" aria-label=${`${words}: back to 0`}
        onClick=${() => onDone(0)}>\u21ba</button>` : null}</div>
    <input type="range" min="-180" max="180" step="1" value=${Math.round(value)} aria-label=${words}
      onInput=${(e) => onLive(Number(e.currentTarget.value))}
      onChange=${(e) => onDone(Number(e.currentTarget.value))} onBlur=${() => onLive(null)} />
  </div>`;
}

// ------------------------------------------------------------------------------------------------- the panel

/**
 * A pose clip's rig: `c` the clip, `set(patch, label)` its change, `look` whose rig ("link" or a person's look),
 * `local` the playhead's seconds into the clip, `len` the clip's seconds, `goTo(seconds into the clip)`, `used` the
 * cutscene's pose keys in its other clips, `become(move, times)` the clip made a ready one, `fx` and `setFx` whether an
 * epic one brings its flashes and sounds
 */
export function RigPanel({ c, set, look, local, len, goTo, used = 0, become, fx, setFx }) {
  const keys = arr(c.keys).filter((k) => k && typeof k === "object");
  const t = snap(Math.max(0, Math.min(len, local)));
  const at = keys.findIndex((k) => Math.abs((k.at ?? 0) - t) < FRAME / 2);
  const key = at >= 0 ? keys[at] : null;
  const [picked, setPicked] = useState("right_shoulder");
  const [live, setLive] = useState(null);  // {joint, bend} while a slider is held
  useEffect(() => setLive(null), [t, picked, keys.length]);
  const missing = MISSING[look] || [];
  const base = key ? clean(key.bends) : clean(poseAt(keys, t));
  const shown = live ? { ...base, [live.joint]: live.bend } : base;
  const travel = travelAt(keys, t);
  const [open, setOpen] = useState(keys.length < 2);  // the ready animations shown (a new clip: they're where to start)
  const ready = moveOf(c.name);
  const total = used + keys.length;

  // Keys written back sorted, none two on one frame, within the clip
  const writeKeys = (list, label, extra = {}) => {
    const byFrame = new Map();
    for (const k of list) byFrame.set(Math.round((k.at ?? 0) * FPS), k);
    const out = [...byFrame.entries()].sort((a, b) => a[0] - b[0]).map(([f, k]) => {
      const next = { at: Math.round((f / FPS) * 100) / 100, ...cleanTravel(k), bends: clean(k.bends) };
      if (k.ease && k.ease !== "smooth") next.ease = k.ease;
      return next;
    });
    set({ keys: out, name: undefined, ...extra }, label);
  };
  // The pose at the playhead changed: its key's, or a new key there (auto-key)
  const putPose = (bends, label) => {
    if (key) writeKeys(keys.map((k, i) => (i === at ? { ...k, bends } : k)), label);
    else {
      if (total >= KEYS_MAX) return;
      writeKeys([...keys, { at: t, bends, ...travel }], label);
    }
    sfx("place");
  };
  const bendJoint = (j, axis, v) => {
    const b = bendOf(base, j);
    b[axis] = v;
    setLive(null);
    putPose({ ...base, [j]: b }, "bend a joint");
  };

  const takeTo = (which, v) => {
    const next = { move: travel.move.slice(), spin: travel.spin, flip: travel.flip };
    if (typeof which === "number") next.move[which] = v;
    else next[which] = v;
    if (key) writeKeys(keys.map((k, i) => (i === at ? { ...k, ...next } : k)), "change where a key takes them");
    else if (total < KEYS_MAX) writeKeys([...keys, { at: t, bends: base, ...next }], "change where a key takes them");
  };

  const step = (dir) => {
    const times = keys.map((k) => k.at ?? 0);
    const next = dir > 0 ? times.find((x) => x > t + FRAME / 2) : times.slice().reverse().find((x) => x < t - FRAME / 2);
    if (next !== undefined) goTo(next);
  };
  const jointWords = JOINTS.find((j) => j[0] === picked);
  const pickedBend = bendOf(shown, picked);
  const past = keys.filter((k) => (k.at ?? 0) > len + 1e-6).length;
  const lastAt = keys.length ? keys[keys.length - 1].at ?? 0 : 0;

  return html`<div class="ct-rig" data-rig=${look}>
    <details class="ct-more" data-sec="moves" open=${open} onToggle=${(e) => setOpen(e.currentTarget.open)}>
      <summary>${ready ? html`Ready animation: <b>${ready.words}</b>` : "Ready animations"}</summary>
      <p class="ct-hint">Click one and the clip becomes it. Then change any of it below.</p>
      <${MovePicker} value=${c.name} fx=${fx} setFx=${setFx} room=${KEYS_MAX - used} onPick=${(m) => {
        become(m);
        goTo(0);
      }} />
      ${ready && ready.loop !== undefined ? html`<${WordSlider} name="times" label="How many times it goes round"
        value=${timesOf(ready, keys)} min=${1} max=${TIMES_MAX} ends=${["Once", "Many"]} words=${(v) => (v === 1 ?
        "Once" : `${v} times`)} onChange=${(v) => become(ready, v)} />` : null}
    </details>
    <${RigView} bends=${shown} travel=${travel} picked=${picked} onPick=${setPicked} height=${HEIGHTS[look] || 66} missing=${missing} />

    <div class="ct-keys" data-keys=${keys.length}>
      <div class="ct-keys-strip" title="The clip's keys: click one to go to it">
        ${keys.map((k, i) => html`<button type="button" key=${i} class=${"ct-key" + (i === at ? " on" : "") +
          ((k.at ?? 0) > len ? " past" : "")} style=${{ left: `${Math.min(100, ((k.at ?? 0) / Math.max(len, 0.05)) * 100)}%` }}
          title=${`A key at ${round1(k.at ?? 0)}s`} aria-label=${`Key ${i + 1}, at ${round1(k.at ?? 0)}s`}
          onClick=${() => goTo(k.at ?? 0)} />`)}
        <i class="ct-keys-head" style=${{ left: `${Math.min(100, (t / Math.max(len, 0.05)) * 100)}%` }} />
      </div>
      <div class="ct-row ct-keys-acts">
        <button type="button" class="ct-btn ghost" data-act="key-prev" onClick=${() => step(-1)}
          title="The key before">\u25c0</button>
        ${key ? html`<button type="button" class="ct-btn danger" data-act="key-delete" onClick=${() => {
            writeKeys(keys.filter((_, i) => i !== at), "delete a key");
            sfx("erase");
          }}>Delete this key</button>` :
          html`<button type="button" class="ct-btn" data-act="key-add" disabled=${total >= KEYS_MAX} onClick=${() => {
            writeKeys([...keys, { at: t, bends: base, ...travel }], "add a key");
            sfx("place");
          }}>\u25c6 Key here</button>`}
        <button type="button" class="ct-btn ghost" data-act="key-next" onClick=${() => step(1)}
          title="The key after">\u25b6</button>
        <span class="ct-hint">${key ? `On key ${at + 1} of ${keys.length}, at ${round1(t)}s` :
          `${round1(t)}s into the clip: between keys`}</span>
      </div>
      ${key && at > 0 ? html`<label class="ct-field ct-inline" data-field="ease"><span>Into this key</span>
        <select value=${key.ease || "smooth"} onChange=${(e) => writeKeys(keys.map((k, i) => (i === at ?
          { ...k, ease: e.currentTarget.value } : k)), "change a key's ease")}>
          ${KEY_EASES.map(([id, w]) => html`<option value=${id}>${w}</option>`)}</select></label>` : null}
      ${total >= KEYS_MAX ? html`<p class="ct-hint ct-warn">This cutscene is full (${KEYS_MAX} keys): a bend changes the
        key you're on.</p>` : null}
      ${past ? html`<div class="ct-row ct-warn" data-keys-past=${past}><span>${past} key${past === 1 ? " lies" :
        "s lie"} past the clip's end.</span>
        <button type="button" class="ct-btn ghost" onClick=${() => set({ seconds: round1(Math.ceil(lastAt * 10) / 10) },
          "lengthen the clip")}>Lengthen the clip</button>
        <button type="button" class="ct-btn ghost" onClick=${() => writeKeys(keys.map((k) => ({ ...k,
          at: (k.at ?? 0) * (len / Math.max(lastAt, 0.05)) })), "fit the keys into the clip")}>Squeeze the keys in</button>
      </div>` : null}
    </div>

    <label class="ct-field" data-field="joint"><span>The joint (or click it on the mannequin)</span>
      <select value=${picked} onChange=${(e) => setPicked(e.currentTarget.value)}>
        ${JOINTS.map(([id, w]) => html`<option value=${id}>${w}${missing.includes(id) ? " (this look hasn't it)" :
          bendOf(shown, id).some((n) => n) ? " \u2022" : ""}</option>`)}</select></label>
    ${missing.includes(picked) ? html`<p class="ct-hint ct-warn">This look has no ${jointWords[1].toLowerCase()}: a
      bend there shows on Link and other looks, not on this one.</p>` : null}
    <div class="ct-bends">
      ${jointWords[2].map((words, axis) => html`<${BendSlider} key=${picked + axis} joint=${picked} axis=${axis}
        words=${words} value=${pickedBend[axis]}
        onLive=${(v) => {
          if (v === null) return setLive(null);
          const b = bendOf(base, picked);
          b[axis] = v;
          setLive({ joint: picked, bend: b });
        }}
        onDone=${(v) => bendJoint(picked, axis, v)} />`)}
    </div>
    <div class="ct-row">
      <button type="button" class="ct-btn ghost" data-act="reset-joint" onClick=${() => {
        const b = { ...base };
        delete b[picked];
        putPose(b, "reset a joint");
      }}>Reset the joint</button>
      <button type="button" class="ct-btn ghost" data-act="reset-pose" onClick=${() => putPose({}, "reset the pose")}>
        Reset the pose</button>
      <button type="button" class="ct-btn ghost" data-act="mirror" title="Left and right swapped"
        onClick=${() => putPose(mirrorBends(base), "mirror the pose")}>Mirror</button>
      <button type="button" class="ct-btn ghost" data-act="copy-pose" onClick=${() => {
        clipboard = clean(base);
        sfx("pick");
      }}>Copy</button>
      <button type="button" class="ct-btn ghost" data-act="paste-pose" disabled=${!clipboard}
        onClick=${() => clipboard && putPose({ ...clipboard }, "paste a pose")}>Paste</button>
    </div>

    <div class="ct-field" data-field="poses"><span>Ready poses: one makes a key at the playhead</span>
      <div class="ct-rig-tiles">
        ${POSES.map(([id, w, bends]) => html`<button type="button" key=${id} class="ct-chip" data-pose=${id}
          onClick=${() => putPose({ ...bends }, "put a ready pose")}>${w}</button>`)}
      </div></div>
    <${EzSection} title="Where it takes them" name="travel"
      help="At this key, from where they stood as the clip began. They stay where the last key leaves them.">
      ${TRAVELS.map(([name, label, which, min, max, st, ends, words]) => {
        const v = typeof which === "number" ? travel.move[which] : travel[which];
        return html`<${WordSlider} key=${name} name=${name} label=${label} value=${v} min=${Math.min(min, v)}
          max=${Math.max(max, v)} step=${st} ends=${ends} words=${words} onChange=${(n) => takeTo(which, n)} />`;
      })}
    </${EzSection}>
    <${Toggle} name="exact" art="ct:pose" label="Exactly this pose (off: laid over what they're doing, so they can walk and wave)"
      on=${!!c.exact} onChange=${(v) => set({ exact: v || undefined })} />
    <${Toggle} name="hold" art="ct:act" label="Keep the last pose to the film's end (else it lets go at the clip's end)"
      on=${!!c.hold} onChange=${(v) => set({ hold: v || undefined })} />
    <p class="ct-hint">The bends are about their own body's ways, so the same pose fits Link and every look. "Left" is theirs: on your right when they face you.</p>
  </div>`;
}

export { obj };
