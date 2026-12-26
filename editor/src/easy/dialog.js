// A dialog of simple mode's: a panel over the screen, the room dimmed behind it. Escape or the corner's close puts it
// away (where it can be). The panel takes the keyboard's focus (or what's marked data-autofocus, a name to type), so
// Tab goes on from its top, and the focus goes back where it was after. It rises in as it opens, and as it's put away
// its afterimage sinks and fades (ui/motion.js), the room already back under it.
//
//   html`<${Dialog} id="ez-build" title="Your game file" onClose=${close} wide>...<//>`
//
// banner: a picture its head is laid over (the welcome's)
import { html, useEffect, useRef } from "../lib/html.js";
import { Art } from "../ui/art.js";
import { useLeave } from "../ui/motion.js";

export function Dialog({ id, title, onClose, wide = false, children, class: cls = "", label, banner = null }) {
  const box = useRef(null);
  const away = useLeave("ui-leaving");
  useEffect(() => {
    const before = document.activeElement;
    const first = box.current && (box.current.querySelector("[data-autofocus]") || box.current);
    if (first) first.focus({ preventScroll: true });
    const keys = (e) => {
      if (e.key === "Escape" && onClose) {
        e.stopPropagation();
        onClose();
      }
    };
    window.addEventListener("keydown", keys);
    return () => {
      window.removeEventListener("keydown", keys);
      if (before && before.focus && before.isConnected) before.focus({ preventScroll: true });
    };
  }, []);
  return html`<div class="ez-backdrop" ref=${away} onPointerDown=${(e) => {
      if (e.target === e.currentTarget && onClose) onClose();
    }}>
    <section class=${`ez-dialog${wide ? " wide" : ""} ${cls}`} id=${id} role="dialog" aria-modal="true"
      aria-label=${label || title} tabindex="-1" ref=${box}>
      ${title || onClose ? html`<header class=${"ez-dialog-head" + (banner ? " with-banner" : "")}>
        ${banner}
        ${title ? html`<h2>${title}</h2>` : html`<span />`}
        ${onClose ? html`<button type="button" class="ez-x" aria-label="Close" onClick=${onClose}>
          <${Art} name="ui:close" size=${20} /></button>` : null}
      </header>` : null}
      <div class="ez-dialog-body">${children}</div>
    </section>
  </div>`;
}
