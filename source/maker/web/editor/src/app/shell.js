// The screen (DESIGN.md, "The screen"): the top bar, the tree on the left, the view in the middle, the inspector on
// the right, Problems and the Meter at the bottom; and the keys: undo, redo, save.
import { html, useEffect } from "../lib/html.js";
import { Datalists } from "../forms/index.js";
import { store } from "../store.js";
import { Toasts } from "../ui/index.js";
import { Bottom } from "./bottom.js";
import { save } from "./files.js";
import { Inspector, Middle } from "./formview.js";
import { TopBar } from "./topbar.js";
import { Tree } from "./tree.js";

function keys(e) {
  if (!(e.ctrlKey || e.metaKey) || e.altKey) return;
  const k = e.key.toLowerCase();
  if (k === "z" && !e.shiftKey) {
    e.preventDefault();
    store.undo();
  } else if ((k === "z" && e.shiftKey) || k === "y") {
    e.preventDefault();
    store.redo();
  } else if (k === "s") {
    e.preventDefault();
    save({ as: e.shiftKey });
  }
}

export function App() {
  useEffect(() => {
    window.addEventListener("keydown", keys);
    return () => window.removeEventListener("keydown", keys);
  }, []);
  return html`<div class="app">
    <${TopBar} />
    <${Tree} />
    <${Middle} />
    <${Inspector} />
    <${Bottom} />
    <${Toasts} />
    <${Datalists} />
  </div>`;
}
