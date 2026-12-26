// The cutscenes part (README.md, "Cutscenes"): the project's cutscenes (/cutscenes) and a cutscene's editor
// (/cutscenes/N), the same in simple and advanced mode: the timeline is the beginner's tool and keeps every setting.
// The format's form stays a click away in advanced mode for the deeper pointers (a track's or a clip's own).
import { get } from "../lib/pointer.js";
import { store } from "../store.js";
import { registerView } from "../views.js";
import "./art.js";
import { CutsceneView, CutscenesView } from "./view.js";

if (typeof document !== "undefined" && !document.querySelector("link[data-part=cutscenes]")) {
  const css = document.createElement("link");
  css.rel = "stylesheet";
  css.href = new URL("./cutscenes.css", import.meta.url).href;
  css.dataset.part = "cutscenes";
  document.head.appendChild(css);
}

const isObj = (v) => !!v && typeof v === "object" && !Array.isArray(v);

registerView({ id: "cutscenes", priority: 10, component: CutscenesView, match: (ptr) => (ptr === "/cutscenes" ? {} : null) });
registerView({ id: "cutscene", priority: 10, component: CutsceneView,
               match: (ptr) => (/^\/cutscenes\/\d+$/.test(ptr) && isObj(get(store.project, ptr)) ? {} : null) });
