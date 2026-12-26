// The ground tools' drawings laid with a place's own floor and wall out of the maker's copy: the shapes stay the editor's
// (rooms/art.js), their sand and brick the game's stone. ground(at, an SVG) -> the same with its fills the game's;
// ground(at, "slab") -> a slab of it, a canvas.
import { canvas, each, grow } from "./pix.js";

const kept = new WeakMap();  // {a game's pictures: its patterns}

function patterns(at) {
  if (!kept.has(at)) {
    const shade = (c, by) => grow(each(c, ([r, g, b]) => [r * by, g * by, b * by, 255]), 2);
    const [floor, wall] = [at("ground_floor"), at("ground_wall")];
    const pics = { top: shade(floor, 1.25), left: shade(wall, 0.75), right: shade(wall, 1), wall: shade(wall, 1.3) };
    // Each one's square laid on its side of the slab: along, down, and where it begins
    const laid = { top: "9 4.5 -9 4.5 24 15", left: "9 4.5 0 9 6 24", right: "9 -4.5 0 9 24 33", wall: "19 0 0 15 5 10" };
    kept.set(at, { pics, defs: "<defs>" + Object.entries(laid).map(([k, m]) => `<pattern id="look-${k}" width="1" ` +
      `height="1" patternUnits="userSpaceOnUse" patternTransform="matrix(${m})"><image href="${pics[k].toDataURL()}" ` +
      `width="1.02" height="1.02" preserveAspectRatio="none"/></pattern>`).join("") + "</defs>" });
  }
  return kept.get(at);
}

const FILLS = { "#d8c08a": "top", "#a88d5a": "left", "#bea270": "right", "#9aa1ad": "wall", "#b7c98a": "wall" };

export function ground(at, svg) {
  const { pics, defs } = patterns(at);
  if (svg !== "slab") {
    return svg.replace(/fill="(#[0-9a-f]{6})"/g, (all, c) => (FILLS[c] ? `fill="url(#look-${FILLS[c]})"` : all))
      .replace(/>/, ">" + defs);
  }
  const out = canvas(192, 192), g = out.getContext("2d");
  const side = (pic, ...m) => {
    g.setTransform(...m.map((v) => v * 4));
    g.drawImage(pic, 0, 0, 1, 1);
  };
  side(pics.left, 18, 9, 0, 12, 6, 21);
  side(pics.right, 18, -9, 0, 12, 24, 30);
  side(pics.top, 18, 9, -18, 9, 24, 12);
  return out;
}
