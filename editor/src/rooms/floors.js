// The floors and walls of simple mode's plan as they are in the game: a look's own texture (the kit's, look.js), tinted
// and as large as the room has it, laid on the canvas from the world's own origin, so it lies as it does in 3D.
//
//   material(ctx, plan, look, fallback)   a fill for the plan's canvas: the look's texture as a pattern, or its plain
//                                         colour (while the textures load, too: the plan draws again once they're in)
import { entryOf, isGames, loadTextures, lookParts, gamesPicture, swatchCanvas } from "./look.js";
import { onRom } from "../app/rom.js";

const TILE = 192;  // (rooms.py's TEXTURE_SIZE: how many units a texture covers where its look doesn't say)
let textures = null;  // {a texture's name: it}
const waiting = new Set();

function ask(plan) {
  if (textures || waiting.has(plan)) return;
  waiting.add(plan);
  loadTextures().then((list) => {
    textures = new Map(list.map((t) => [t.name, t]));
    waiting.delete(plan);
    plan.redraw();
  }, () => waiting.delete(plan));
}

// One of Ocarina's turned over at each edge it's mirrored at, as the game repeats it: its canvas two whole times over
const doubled = new WeakMap();
function repeated(tex, colour) {
  const one = swatchCanvas(tex, colour);
  if (!tex.across && !tex.down) return one;
  if (!doubled.has(one)) {
    const [nx, ny] = [tex.across ? 2 : 1, tex.down ? 2 : 1];
    const c = document.createElement("canvas");
    c.width = one.width * nx;
    c.height = one.height * ny;
    const ctx = c.getContext("2d");
    for (let y = 0; y < ny; y++) {
      for (let x = 0; x < nx; x++) {
        ctx.setTransform(x ? -1 : 1, 0, 0, y ? -1 : 1, x ? c.width : 0, y ? c.height : 0);
        ctx.drawImage(one, 0, 0);
      }
    }
    doubled.set(one, c);
  }
  return doubled.get(one);
}

// (the plans with one of Ocarina's in them, drawn again as the maker's ROM of it comes or goes)
const drawn = new Set();
onRom(() => {
  const them = [...drawn];
  drawn.clear();
  for (const plan of them) plan.redraw();
});

function games(ctx, plan, texture, colour, size, plain) {
  drawn.add(plan);
  const entry = entryOf(texture);
  const tex = entry && gamesPicture(texture, () => plan.redraw());
  if (!tex) return entry ? `rgb(${entry.mean.map((v, k) => Math.round((v * colour[k]) / 255)).join(", ")})` : plain;
  const pattern = ctx.createPattern(repeated(tex, colour), "repeat");
  const [ox, oy] = plan.toScreen(0, 0);
  const k = ((typeof size === "number" ? size : entry.size) * plan.scale) / tex.width;
  pattern.setTransform(new DOMMatrix([k, 0, 0, k, ox, oy]));
  return pattern;
}

export function material(ctx, plan, look, fallback) {
  const { texture, colour, size } = lookParts(look, fallback);
  const plain = `rgb(${colour.join(", ")})`;
  if (!texture) return plain;
  if (isGames(texture)) return games(ctx, plan, texture, colour, size, plain);
  if (!textures) {
    ask(plan);
    return plain;
  }
  const tex = textures.get(texture);
  if (!tex) return plain;
  const pattern = ctx.createPattern(swatchCanvas(tex, colour), "repeat");
  const [ox, oy] = plan.toScreen(0, 0);
  const k = ((typeof size === "number" ? size : TILE) * plan.scale) / tex.width;
  pattern.setTransform(new DOMMatrix([k, 0, 0, k * tex.width / tex.height, ox, oy]));
  return pattern;
}
