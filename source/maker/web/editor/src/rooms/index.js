// The rooms part (README.md, "Rooms"): the room view, where a maker draws a room (a room on a grid painted with its
// legend's letters, a box room sized by its edges, both beside the 3D view), and the inspector of a room's pieces; and
// in simple mode (README.md, "Simple mode: the room canvas") the room with its palette, its ground tools and pictures.
import { registerInspector, registerView } from "../views.js";
import { isSimple } from "../mode.js";
import { PieceInspector } from "./piece.js";
import { RoomView } from "./view.js";
import { EasyRoomView } from "./easy.js";
import "./art.js";
import "./easy-parts.js";

// (the part's look: its own file, on ui/theme.css's variables)
if (!document.querySelector("link[data-part=rooms]")) {
  const link = document.createElement("link");
  link.rel = "stylesheet";
  link.href = new URL("./rooms.css", import.meta.url).href;
  link.dataset.part = "rooms";
  document.head.appendChild(link);
}

registerView({ id: "rooms", priority: 10, component: RoomView,
               match: (ptr) => (/^\/scenes\/\d+\/rooms\/\d+$/.test(ptr) ? {} : null) });
// Simple mode's room (EASY.md): the palette, the plan with pictures, the ground tools and the 3D peek
registerView({ id: "rooms-easy", priority: 20, component: EasyRoomView,
               match: (ptr) => (isSimple() && /^\/scenes\/\d+\/rooms\/\d+$/.test(ptr) ? {} : null) });

registerInspector({ id: "rooms.piece", priority: 10, component: PieceInspector,
                    match: (ptr, value) => (/^\/scenes\/\d+\/rooms\/\d+\/pieces\/\d+$/.test(ptr) && value &&
                                            typeof value === "object" && !Array.isArray(value) ? {} : null) });
