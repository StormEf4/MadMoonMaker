// The parts' pictures as images, for the plan's canvas (simple mode): each registered SVG (src/ui/art.js) made an
// image once, drawn when it has loaded. picture(name, onLoad) answers the image while it's ready, else null (and calls
// onLoad once it is, so the plan draws again).
import { artSource, artSvg } from "../ui/art.js";

const SIZE = 128;  // (drawn at 64 px or less, on a screen of up to twice the pixels)
const images = new Map();  // name -> {img, ready, waiting: Set}

// (an image's SVG needs its namespace, and a size of its own: any the art gave is replaced)
function sized(svg) {
  return svg.replace(/^\s*<svg([^>]*)>/, (m, attrs) => {
    let a = attrs.replace(/\s(width|height)\s*=\s*("[^"]*"|'[^']*')/g, "");
    if (!/\sxmlns\s*=/.test(a)) a += ' xmlns="http://www.w3.org/2000/svg"';
    return `<svg${a} width="${SIZE}" height="${SIZE}">`;
  });
}

export function picture(name, onLoad) {
  if (!name) return null;
  const source = artSource(name);
  return (source && source.image(name, onLoad)) || drawing(source ? source.fallback(name) : name, onLoad);
}

function drawing(name, onLoad) {
  let it = images.get(name);
  if (!it) {
    const svg = artSvg(name);
    if (!svg) return null;
    const img = new Image();
    it = { img, ready: false, waiting: new Set() };
    images.set(name, it);
    img.onload = () => {
      it.ready = true;
      for (const f of [...it.waiting]) f();
      it.waiting.clear();
    };
    img.onerror = () => images.delete(name);
    img.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(sized(svg));
  }
  if (it.ready) return it.img;
  if (onLoad) it.waiting.add(onLoad);
  return null;
}
