// The models' pictures (ui/art.js's "model:ID", the enemies' "enemy:KIND", the people's "look:LOOK", the scenery's
// "piece:KIND", the game's own things' "prop:NAME" and every tool's and item's icons.js names): each drawn once from the
// maker's own ROM (a piece of scenery, the kit's own, from makerkit), when a tile of it is on the screen, and kept while
// the editor's open. Until the ROM's chosen, or where the browser has no WebGL, a drawing of the editor's own stands for
// it: its own, or its group's.
import { html, useEffect, useRef, useState } from "../lib/html.js";
import * as THREE from "../lib/three.js";
import { Art, SvgArt, artSource, artSvg, registerArtSource } from "../ui/art.js";
import { onRom, rom, useRom } from "../app/rom.js";
import { useLook } from "../look/look.js";
import { modelOf, readArt, readable } from "./catalog.js";
import { firstPicture, keepFirst } from "./first.js";
import { iconOf } from "./icons.js";
import { ENEMY_MODELS, PEOPLE, fighterParts, one, placed } from "./stand.js";
import { load, loadPiece } from "./shelf.js";
import { propPicture } from "../props/looks.js";
import { aim } from "./mesh.js";

const SIZE = 128;  // px: a tile's picture on a screen of twice the pixels
const KEPT = 600;
const drawn = new Map();  // {its name: its canvas}, the last used last
let studio = null;  // {renderer, scene, camera}, or false: no WebGL here

function studioOf() {
  if (studio === null) {
    try {
      const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
      renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
      renderer.setSize(SIZE, SIZE, false);
      renderer.setClearColor(0, 0);
      studio = { renderer, scene: new THREE.Scene(), camera: new THREE.OrthographicCamera() };
    } catch (e) {
      studio = false;
    }
  }
  return studio;
}

const overs = new Map();  // {a drawing laid over a picture: its image, loading}
function overOf(svg) {
  if (!svg) return Promise.resolve(null);
  if (!overs.has(svg)) {
    overs.set(svg, new Promise((done) => {
      const img = new Image();
      img.onload = () => done(img);
      img.onerror = () => done(null);
      img.src = "data:image/svg+xml;charset=utf-8," +
        encodeURIComponent(svg.replace("<svg", `<svg xmlns="http://www.w3.org/2000/svg" width="${SIZE}" height="${SIZE}"`));
    }));
  }
  return overs.get(svg);
}

function draw(node, { zoom = 1, turn, high, px = SIZE, light = 1 } = {}, over = null) {
  const s = studioOf();
  s.renderer.setSize(px, px, false);
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = px;
  const copy = node.clone();
  s.scene.add(copy);
  aim(s.camera, copy, turn, high);
  s.camera.zoom = zoom;
  s.camera.updateProjectionMatrix();
  s.renderer.render(s.scene, s.camera);
  s.scene.remove(copy);
  const ctx = canvas.getContext("2d");
  if (light !== 1) ctx.filter = `brightness(${light})`;
  ctx.drawImage(s.renderer.domElement, 0, 0);
  ctx.filter = "none";
  if (over) ctx.drawImage(over, 0, 0, px, px);
  return canvas;
}

// What a name's a picture of: {parts, zoom, over} (icons.js), {piece} (a piece of scenery), or null
function meant(name) {
  if (name.startsWith("piece:")) return { piece: name.slice(6) };
  if (name.startsWith("model:")) {
    const { id, look } = readArt(name);
    return { parts: [one(id, look)] };
  }
  if (name.startsWith("look:")) return PEOPLE[name.slice(5)] ? { parts: [PEOPLE[name.slice(5)]] } : null;
  if (name.startsWith("fighter:")) {
    const parts = fighterParts(name.slice(8));
    return parts ? { parts } : null;
  }
  if (name.startsWith("enemy:")) {
    const [key, variant] = name.slice(6).split(":"), kinds = ENEMY_MODELS[key];
    return kinds ? { parts: kinds[variant] || kinds[""] } : null;
  }
  if (name.startsWith("prop:")) return propPicture(name);
  return iconOf(name);
}

// Whether it can be drawn yet: every part of it is one of the lists', its game's ROM here
const ready = (it) => !!it && (it.parts ? it.parts.every((p) => modelOf(p.id) && readable(p.id)) : rom.state === "ok");

// Its parts together, each at the world's size and where it stands; one alone is its own node, at its own size
async function made(it, wanted) {
  if (it.piece) return loadPiece(it.piece);
  const nodes = await Promise.all(it.parts.map((p) => load(p.id, p.look, wanted)));
  if (nodes.some((n) => !n)) return null;
  if (nodes.length === 1 && !it.parts[0].turn) return nodes[0];
  const all = new THREE.Group();
  it.parts.forEach((p, k) => {
    all.add(placed(nodes[k].clone(), p, modelOf(p.id).scale));
  });
  return all;
}

function fallback(name) {
  if (artSvg(name)) return name;
  if (name.startsWith("fighter:") && artSvg("boss:" + name.slice(8))) return "boss:" + name.slice(8);
  if (name.startsWith("enemy:")) {  // (its kind's, whichever of them; one of Ocarina's, the one there is of the other game)
    const kin = "enemy:" + name.slice(6).split(":")[0].replace(/^oot_/, "");
    if (artSvg(kin)) return kin;
  }
  const kind = name.startsWith("prop:") && name.split(":").slice(0, 2).join(":");  // (its kind's, whatever its size)
  if (kind && artSvg(kind)) return kind;
  const it = meant(name);
  const m = it && it.parts && modelOf(it.parts[0].id);
  return "group:" + (m ? m.group : "enemies");
}

// A model's picture, asked for once it's wanted: its canvas now if it's kept, else null and `done` once it's drawn
function ask(name, wanted, done) {
  const have = drawn.get(name);
  if (have) {
    drawn.delete(name);
    drawn.set(name, have);
    return have;
  }
  const it = meant(name);
  if (!ready(it) || !studioOf()) return null;
  Promise.all([made(it, wanted), overOf(it.over)]).then(([node, over]) => {
    if (!node) return;
    if (!drawn.has(name)) {
      drawn.set(name, draw(node, it, over));
      keepFirst(name, drawn.get(name));
      while (drawn.size > KEPT) drawn.delete(drawn.keys().next().value);
    }
    done(drawn.get(name));
  });
  return null;
}

function ModelArt({ name, size = 40, title, class: cls = "" }) {
  const box = useRef(null);
  const [canvas, setCanvas] = useState(null);
  useRom();
  const state = ready(meant(name));  // (drawn soon: what stands for it shows only if that takes long, md-art's data-soon)
  useEffect(() => {
    let live = true, near = false;
    setCanvas(null);
    const want = () => {
      const have = ask(name, () => live && near, (c) => live && setCanvas(c));
      if (have) setCanvas(have);
    };
    const eye = new IntersectionObserver((entries) => {
      const now = entries[entries.length - 1].isIntersecting;
      if (now && !near) {
        near = true;
        want();
      } else near = now;
    }, { rootMargin: "80px" });
    eye.observe(box.current);
    return () => {
      live = false;
      eye.disconnect();
    };
  }, [name, state]);
  const own = useRef(null);
  const shown = canvas || firstPicture(name);
  useEffect(() => {
    if (!shown || !own.current) return;
    const ctx = own.current.getContext("2d");
    ctx.drawImage(shown, 0, 0);
  }, [shown]);
  const label = title ? { role: "img", "aria-label": title, title } : { "aria-hidden": "true" };
  return html`<span ref=${box} class=${"art md-art " + cls} style=${{ width: `${size}px`, height: `${size}px` }}
    data-art=${name} data-drawn=${shown ? "model" : "drawing"} data-soon=${state && !shown ? "" : null}
    ...${label}>${shown ? html`<canvas ref=${own} width=${shown.width} height=${shown.height} />` :
      html`<${Stand} name=${name} size=${size} />`}</span>`;
}

// What stands for a picture until it's drawn, or while its game's copy isn't here: another of the editor's drawings, or
// where the editor wears a game's look, that game's icon for its kind ("stand:bosses")
function Stand({ name, size }) {
  useLook();
  const as = fallback(name), it = meant(name), m = it && it.parts && modelOf(it.parts[0].id);
  if (!it && name.startsWith("prop:")) return html`<${SvgArt} name=${as} size=${size} />`;  // (it has no look: its mark)
  const kind = "stand:" + (m ? m.group.split("/")[0] : it && it.piece ? "props" : "enemies");
  return artSource(kind) ? html`<${Art} name=${kind} size=${size} />` : html`<${SvgArt} name=${as} size=${size} />`;
}

const asking = new Map();  // {a name: whoever waits for it on the plan}
const early = new Map();  // {who asked before a ROM was there: the names they asked for}: told once it is
onRom(() => {
  for (const [f, names] of [...early]) {
    if (![...names].some((n) => ready(meant(n)))) continue;
    early.delete(f);  // (they ask again for what still isn't there)
    f();
  }
});

function image(name, onLoad) {
  const can = ready(meant(name));
  if (!can && onLoad) early.set(onLoad, (early.get(onLoad) || new Set()).add(name));
  if (!drawn.has(name) && asking.has(name)) {
    if (onLoad) asking.get(name).add(onLoad);
    return null;
  }
  const waiting = new Set(onLoad ? [onLoad] : []);
  const have = ask(name, () => true, () => {
    asking.delete(name);
    for (const f of waiting) f();
  });
  if (!have && can && studio) asking.set(name, waiting);
  return have;
}

const source = { View: ModelArt, image, fallback };
registerArtSource("model:", source);
registerArtSource("enemy:", source);
registerArtSource("fighter:", source);
registerArtSource("look:", source);
registerArtSource("piece:", source);
registerArtSource("prop:", source);
registerArtSource("", { ...source, has: (name) => !!iconOf(name) });
