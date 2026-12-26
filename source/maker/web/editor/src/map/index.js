// The map part (DESIGN.md, Round 2, "map"; README.md, "The scene's map, the places and the start"): the scene view
// (its map, its ways and keys, its spawns and exits, its settings, its 3D view), the inspectors of a way, a spawn and a
// room chosen on the map, the Places views with the game-room picker, and the Project view with the project's start.
import { registerInspector, registerView } from "../views.js";
import { RoomInspector, SpawnInspector, WayInspector } from "./inspectors.js";
import { PlacesView, PlaceView } from "./places.js";
import { SceneView } from "./scene.js";
import { ProjectView } from "./start.js";
import "./easy.js";  // (simple mode's map: EASY.md)

// The part's look, beside its modules
const link = document.createElement("link");
link.rel = "stylesheet";
link.href = new URL("./map.css", import.meta.url).href;
document.head.appendChild(link);

const is = (re) => (ptr) => (re.test(ptr) ? {} : null);

registerView({ id: "map-scene", priority: 10, match: is(/^\/scenes\/\d+$/), component: SceneView });
registerView({ id: "map-places", priority: 10, match: is(/^\/places$/), component: PlacesView });
registerView({ id: "map-place", priority: 10, match: is(/^\/places\/\d+$/), component: PlaceView });
registerView({ id: "map-project", priority: 10, match: (ptr) => (ptr === "" ? {} : null), component: ProjectView });

registerInspector({ id: "map-way", priority: 10, match: is(/^\/scenes\/\d+\/doors\/\d+$/), component: WayInspector });
registerInspector({ id: "map-spawn", priority: 10, match: is(/^\/scenes\/\d+\/spawns\/\d+$/),
                    component: SpawnInspector });
// (below a room part's own inspector, should it have one: this is the map's summary of the room)
registerInspector({ id: "map-room", priority: 5, match: is(/^\/scenes\/\d+\/rooms\/\d+$/), component: RoomInspector });
