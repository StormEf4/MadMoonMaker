// Motion that answers the maker (ui/theme.css's --dur-* and --ease-*): what's put away leaves an afterimage that sinks
// and fades, while the editor under it is already as it is now. The afterimage is a copy of the element at its last
// place on the screen, appended to the page's body: inert, hidden from the accessibility tree, with no ids, no data-
// attributes and no roles (nothing finds it, nothing clicks it), its canvases' pictures copied, and its root's class
// `from` swapped for `to` where given (so no part's own selectors find it). It's removed when its animation ends.
// Nothing at all with prefers-reduced-motion.
//
//   leave(el, "ez-leaving");                       // el's CSS animates `.ez-leaving` (and its children) out
//   const ref = useLeave("wb-leaving", "wb", "wb-leaving");  // a ref for an element that comes and goes
import { useRef } from "../lib/html.js";

const reduced = () => typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;

function scrub(node) {
  for (const el of [node, ...node.querySelectorAll("*")]) {
    for (const a of [...el.attributes]) {
      if (a.name === "id" || a.name === "role" || a.name === "tabindex" || a.name === "for" || a.name === "name" ||
          a.name.startsWith("data-") || a.name.startsWith("aria-")) el.removeAttribute(a.name);
    }
  }
}

export function leave(el, cls, from = null, to = null) {
  if (!el || !el.isConnected || reduced()) return null;
  const r = el.getBoundingClientRect();
  if (!r.width || !r.height) return null;
  const ghost = el.cloneNode(true);
  const canvases = el.querySelectorAll("canvas");
  ghost.querySelectorAll("canvas").forEach((c, i) => {
    try {
      c.getContext("2d").drawImage(canvases[i], 0, 0);
    } catch (e) {
      // (a WebGL canvas, or one not drawn yet: left blank)
    }
  });
  scrub(ghost);
  if (from) ghost.classList.remove(from);
  if (to) ghost.classList.add(to);
  ghost.classList.add(cls);
  ghost.setAttribute("aria-hidden", "true");
  ghost.inert = true;
  Object.assign(ghost.style, {
    position: "fixed", left: r.left + "px", top: r.top + "px", width: r.width + "px", height: r.height + "px",
    right: "auto", bottom: "auto", margin: "0", maxHeight: "none", pointerEvents: "none",
  });
  document.body.appendChild(ghost);
  let gone = false;
  const done = () => {
    if (!gone) ghost.remove();
    gone = true;
  };
  ghost.addEventListener("animationend", done);
  setTimeout(done, 700);  // (its animation's at most a few hundred milliseconds: never left behind)
  return ghost;
}

// A ref (stable across renders) for an element that comes and goes: its afterimage when it goes. `keep`, where given,
// is a ref object kept pointing at the element too
export function useLeave(cls, from = null, to = null, keep = null) {
  const fn = useRef(null);
  if (!fn.current) {
    let last = null;
    fn.current = (el) => {
      if (keep) keep.current = el;
      if (el) last = el;
      else if (last) {
        leave(last, cls, from, to);
        last = null;
      }
    };
  }
  return fn.current;
}
