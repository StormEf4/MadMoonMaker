// The connect lane (EASY.md, Round 1, "connect"), in simple mode: each part's bubble on the room's plan, the
// connections drawn on it and made by Connect (wires/model.js reads them, connect.js makes and cuts them, picking and
// freeing the flags behind them), rules ("When... then..."), the hints on the plan, the doors', the start point's and the
// Rule's parts in the palette, and their pictures. The dungeon's map in simple mode is src/map/easy.js.
import { registerRoomOverlay } from "../rooms/overlays.js";
import "./art.js";
import "./parts.js";
import { WiresOverlay } from "./overlay.js";
import { HintsOverlay } from "./hints.js";

if (typeof document !== "undefined" && !document.querySelector("link[data-part=wires]")) {
  const link = document.createElement("link");
  link.rel = "stylesheet";
  link.href = new URL("./wires.css", import.meta.url).href;
  link.dataset.part = "wires";
  document.head.appendChild(link);
}

registerRoomOverlay({ id: "hints", order: 5, component: HintsOverlay });
registerRoomOverlay({ id: "wires", order: 10, component: WiresOverlay });
